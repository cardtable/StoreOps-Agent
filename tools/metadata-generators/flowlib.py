"""Tiny DSL that emits Salesforce Flow metadata XML with correct element ordering,
free-form canvas coordinates, and reference validation."""
import re
from collections import defaultdict, deque
from xml.sax.saxutils import escape

API = "62.0"


# ---- value helpers ---------------------------------------------------------
def s(v):  return ("stringValue", v)
def ref(v): return ("elementReference", v)
def b(v):  return ("booleanValue", "true" if v else "false")
def n(v):  return ("numberValue", str(v))


def val(v, ind):
    k, x = v
    return f"{ind}<value>\n{ind}    <{k}>{escape(str(x))}</{k}>\n{ind}</value>\n"


def rval(v, ind, tagname="rightValue"):
    k, x = v
    return f"{ind}<{tagname}>\n{ind}    <{k}>{escape(str(x))}</{k}>\n{ind}</{tagname}>\n"


def conn(tagname, target, ind):
    return f"{ind}<{tagname}>\n{ind}    <targetReference>{target}</targetReference>\n{ind}</{tagname}>\n"


GLOBALS = ("$Flow", "$User", "$Record", "$Api", "$Organization", "$System", "$GlobalConstant")


class Flow:
    def __init__(self, api_name, label, description, run_mode="SystemModeWithoutSharing"):
        self.api, self.label, self.desc, self.run_mode = api_name, label, description, run_mode
        self.nodes = {}          # name -> (type, dict)
        self.order = []
        self.vars, self.formulas, self.templates = [], [], []
        self.start_target = None
        self.record_trigger = None
        self.refs = []           # element references to validate
        self.targets = defaultdict(list)

    # ---- resources
    def var(self, name, dtype="String", inp=False, out=False, desc="", scale=None, coll=False, obj=None, default=None):
        self.vars.append(dict(name=name, dtype=dtype, inp=inp, out=out, desc=desc, scale=scale, coll=coll, obj=obj, default=default))
        return name

    def formula(self, name, dtype, expr, scale=None, desc=""):
        self.formulas.append(dict(name=name, dtype=dtype, expr=expr, scale=scale, desc=desc))
        for m in re.findall(r"\{!([^}]+)\}", expr):
            self.refs.append((name, m))
        return name

    def template(self, name, text):
        self.templates.append((name, text))
        for m in re.findall(r"\{!([^}]+)\}", text):
            self.refs.append((name, m))
        return name

    # ---- nodes
    def _add(self, typ, name, **d):
        assert name not in self.nodes, name
        self.nodes[name] = (typ, d)
        self.order.append(name)
        return name

    def _vref(self, owner, v):
        if v[0] == "elementReference":
            self.refs.append((owner, v[1]))

    def start(self, target):
        self.start_target = target

    def record_start(self, obj, trigger, target, filters, logic="and", require_change=False):
        self.record_trigger = dict(obj=obj, trigger=trigger, filters=filters, logic=logic, require_change=require_change)
        self.start_target = target

    def assign(self, name, label, items, next=None):
        for (r, op, v) in items:
            self.refs.append((name, r)); self._vref(name, v)
        return self._add("assignments", name, label=label, items=items, next=next)

    def decision(self, name, label, rules, default, default_label="Default"):
        for (_, _, _, conds, _) in rules:
            for (l, op, v) in conds:
                self.refs.append((name, l)); self._vref(name, v)
        return self._add("decisions", name, label=label, rules=rules, default=default, default_label=default_label)

    def lookup(self, name, label, obj, filters, next, fault=None, first=True, logic="and", sort=None):
        for (_, _, v) in filters:
            self._vref(name, v)
        return self._add("recordLookups", name, label=label, obj=obj, filters=filters, next=next, fault=fault, first=first, logic=logic, sort=sort)

    def create(self, name, label, obj, fields, next, fault=None):
        for (_, v) in fields:
            self._vref(name, v)
        return self._add("recordCreates", name, label=label, obj=obj, fields=fields, next=next, fault=fault)

    def update(self, name, label, obj, filters, fields, next=None, fault=None):
        for (_, _, v) in filters:
            self._vref(name, v)
        for (_, v) in fields:
            self._vref(name, v)
        return self._add("recordUpdates", name, label=label, obj=obj, filters=filters, fields=fields, next=next, fault=fault)

    def loop(self, name, label, coll, next_value, no_more):
        self.refs.append((name, coll))
        return self._add("loops", name, label=label, coll=coll, next_value=next_value, no_more=no_more)

    def action(self, name, label, action_name, action_type, params, next=None, fault=None):
        for (_, v) in params:
            self._vref(name, v)
        return self._add("actionCalls", name, label=label, action_name=action_name, action_type=action_type, params=params, next=next, fault=fault)

    # ---- graph helpers
    def _edges(self, name):
        typ, d = self.nodes[name]
        out = []
        if typ == "decisions":
            out += [r[4] for r in d["rules"]] + [d["default"]]
        elif typ == "loops":
            out += [d["next_value"], d["no_more"]]
        else:
            out += [d.get("next"), d.get("fault")]
        return [o for o in out if o]

    def validate(self):
        known = set(self.nodes) | {v["name"] for v in self.vars} | {f["name"] for f in self.formulas} | {t[0] for t in self.templates}
        errs = []
        for owner, r in self.refs:
            root = r.split(".")[0]
            if root.startswith("$"):
                if root not in GLOBALS:
                    errs.append(f"{owner}: bad global {r}")
                continue
            if root not in known:
                errs.append(f"{owner}: unknown reference {r}")
        for nm in self.nodes:
            for t in self._edges(nm):
                if t not in self.nodes:
                    errs.append(f"{nm}: unknown target {t}")
        if self.start_target not in self.nodes:
            errs.append(f"start: unknown target {self.start_target}")
        # reachability
        seen, q = set(), deque([self.start_target])
        while q:
            x = q.popleft()
            if x in seen or x not in self.nodes:
                continue
            seen.add(x)
            q.extend(self._edges(x))
        for nm in self.nodes:
            if nm not in seen:
                errs.append(f"unreachable element {nm}")
        for v in self.vars:
            if not re.match(r"^[A-Za-z][A-Za-z0-9_]*$", v["name"]):
                errs.append("bad var name " + v["name"])
        if errs:
            raise SystemExit(f"[{self.api}] validation failed:\n  " + "\n  ".join(errs))

    def _layout(self):
        # BFS depth -> row, siblings spread across columns
        depth = {}
        q = deque([(self.start_target, 1)])
        while q:
            x, dpt = q.popleft()
            if x in depth:
                continue
            depth[x] = dpt
            for t in self._edges(x):
                q.append((t, dpt + 1))
        rows = defaultdict(list)
        for nm in self.order:
            rows[depth.get(nm, 99)].append(nm)
        pos = {}
        for r, names in rows.items():
            for i, nm in enumerate(names):
                pos[nm] = (176 + i * 264, 100 + r * 150)
        return pos

    # ---- emit
    def xml(self):
        self.validate()
        pos = self._layout()
        I = "    "
        by_type = defaultdict(list)
        for nm in self.order:
            by_type[self.nodes[nm][0]].append(nm)

        def head(nm, label):
            x, y = pos[nm]
            return f"{I*2}<name>{nm}</name>\n{I*2}<label>{escape(label)}</label>\n{I*2}<locationX>{x}</locationX>\n{I*2}<locationY>{y}</locationY>\n"

        out = ['<?xml version="1.0" encoding="UTF-8"?>\n<Flow xmlns="http://soap.sforce.com/2006/04/metadata">\n']

        for nm in by_type["actionCalls"]:
            d = self.nodes[nm][1]
            e = f"{I}<actionCalls>\n" + head(nm, d["label"])
            e += f"{I*2}<actionName>{d['action_name']}</actionName>\n{I*2}<actionType>{d['action_type']}</actionType>\n"
            if d["next"]: e += conn("connector", d["next"], I*2)
            if d["fault"]: e += conn("faultConnector", d["fault"], I*2)
            e += f"{I*2}<flowTransactionModel>CurrentTransaction</flowTransactionModel>\n"
            for (pn, v) in d["params"]:
                e += f"{I*2}<inputParameters>\n{I*3}<name>{pn}</name>\n" + val(v, I*3) + f"{I*2}</inputParameters>\n"
            e += f"{I}</actionCalls>\n"
            out.append(e)

        out.append(f"{I}<apiVersion>{API}</apiVersion>\n")

        for nm in by_type["assignments"]:
            d = self.nodes[nm][1]
            e = f"{I}<assignments>\n" + head(nm, d["label"])
            for (r, op, v) in d["items"]:
                e += f"{I*2}<assignmentItems>\n{I*3}<assignToReference>{r}</assignToReference>\n{I*3}<operator>{op}</operator>\n" + val(v, I*3) + f"{I*2}</assignmentItems>\n"
            if d["next"]: e += conn("connector", d["next"], I*2)
            e += f"{I}</assignments>\n"
            out.append(e)

        for nm in by_type["decisions"]:
            d = self.nodes[nm][1]
            e = f"{I}<decisions>\n" + head(nm, d["label"])
            e += conn("defaultConnector", d["default"], I*2)
            e += f"{I*2}<defaultConnectorLabel>{escape(d['default_label'])}</defaultConnectorLabel>\n"
            for (rn, rl, logic, conds, tgt) in d["rules"]:
                e += f"{I*2}<rules>\n{I*3}<name>{rn}</name>\n{I*3}<conditionLogic>{logic}</conditionLogic>\n"
                for (l, op, v) in conds:
                    e += f"{I*3}<conditions>\n{I*4}<leftValueReference>{l}</leftValueReference>\n{I*4}<operator>{op}</operator>\n" + rval(v, I*4) + f"{I*3}</conditions>\n"
                e += conn("connector", tgt, I*3) + f"{I*3}<label>{escape(rl)}</label>\n{I*2}</rules>\n"
            e += f"{I}</decisions>\n"
            out.append(e)

        out.append(f"{I}<description>{escape(self.desc)}</description>\n")
        out.append(f"{I}<environments>Default</environments>\n")

        for fm in self.formulas:
            e = f"{I}<formulas>\n"
            if fm["desc"]: e += f"{I*2}<description>{escape(fm['desc'])}</description>\n"
            e += f"{I*2}<name>{fm['name']}</name>\n{I*2}<dataType>{fm['dtype']}</dataType>\n{I*2}<expression>{escape(fm['expr'])}</expression>\n"
            if fm["scale"] is not None: e += f"{I*2}<scale>{fm['scale']}</scale>\n"
            e += f"{I}</formulas>\n"
            out.append(e)

        out.append(f"{I}<interviewLabel>{escape(self.label)} {{!$Flow.CurrentDateTime}}</interviewLabel>\n")
        out.append(f"{I}<label>{escape(self.label)}</label>\n")

        for nm in by_type["loops"]:
            d = self.nodes[nm][1]
            e = f"{I}<loops>\n" + head(nm, d["label"])
            e += f"{I*2}<collectionReference>{d['coll']}</collectionReference>\n{I*2}<iterationOrder>Asc</iterationOrder>\n"
            e += conn("nextValueConnector", d["next_value"], I*2) + conn("noMoreValuesConnector", d["no_more"], I*2)
            e += f"{I}</loops>\n"
            out.append(e)

        for k, v in (("BuilderType", "LightningFlowBuilder"), ("CanvasMode", "FREE_FORM_CANVAS"), ("OriginBuilderType", "LightningFlowBuilder")):
            out.append(f"{I}<processMetadataValues>\n{I*2}<name>{k}</name>\n{I*2}<value>\n{I*3}<stringValue>{v}</stringValue>\n{I*2}</value>\n{I}</processMetadataValues>\n")
        out.append(f"{I}<processType>AutoLaunchedFlow</processType>\n")

        def filt(filters, ind):
            r = ""
            for (fld, op, v) in filters:
                r += f"{ind}<filters>\n{ind}{I}<field>{fld}</field>\n{ind}{I}<operator>{op}</operator>\n" + val(v, ind + I) + f"{ind}</filters>\n"
            return r

        for nm in by_type["recordCreates"]:
            d = self.nodes[nm][1]
            e = f"{I}<recordCreates>\n" + head(nm, d["label"])
            if d["next"]: e += conn("connector", d["next"], I*2)
            if d["fault"]: e += conn("faultConnector", d["fault"], I*2)
            for (fld, v) in d["fields"]:
                e += f"{I*2}<inputAssignments>\n{I*3}<field>{fld}</field>\n" + val(v, I*3) + f"{I*2}</inputAssignments>\n"
            e += f"{I*2}<object>{d['obj']}</object>\n{I*2}<storeOutputAutomatically>true</storeOutputAutomatically>\n{I}</recordCreates>\n"
            out.append(e)

        for nm in by_type["recordLookups"]:
            d = self.nodes[nm][1]
            e = f"{I}<recordLookups>\n" + head(nm, d["label"])
            e += f"{I*2}<assignNullValuesIfNoRecordsFound>false</assignNullValuesIfNoRecordsFound>\n"
            if d["next"]: e += conn("connector", d["next"], I*2)
            if d["fault"]: e += conn("faultConnector", d["fault"], I*2)
            e += f"{I*2}<filterLogic>{d['logic']}</filterLogic>\n" + filt(d["filters"], I*2)
            e += f"{I*2}<getFirstRecordOnly>{'true' if d['first'] else 'false'}</getFirstRecordOnly>\n{I*2}<object>{d['obj']}</object>\n"
            if d["sort"]:
                e += f"{I*2}<sortField>{d['sort'][0]}</sortField>\n{I*2}<sortOrder>{d['sort'][1]}</sortOrder>\n"
            e += f"{I*2}<storeOutputAutomatically>true</storeOutputAutomatically>\n{I}</recordLookups>\n"
            out.append(e)

        for nm in by_type["recordUpdates"]:
            d = self.nodes[nm][1]
            e = f"{I}<recordUpdates>\n" + head(nm, d["label"])
            if d["next"]: e += conn("connector", d["next"], I*2)
            if d["fault"]: e += conn("faultConnector", d["fault"], I*2)
            e += f"{I*2}<filterLogic>and</filterLogic>\n" + filt(d["filters"], I*2)
            for (fld, v) in d["fields"]:
                e += f"{I*2}<inputAssignments>\n{I*3}<field>{fld}</field>\n" + val(v, I*3) + f"{I*2}</inputAssignments>\n"
            e += f"{I*2}<object>{d['obj']}</object>\n{I}</recordUpdates>\n"
            out.append(e)

        if self.record_trigger is None and self.run_mode:
            out.append(f"{I}<runInMode>{self.run_mode}</runInMode>\n")

        e = f"{I}<start>\n{I*2}<locationX>50</locationX>\n{I*2}<locationY>0</locationY>\n" + conn("connector", self.start_target, I*2)
        if self.record_trigger:
            rt = self.record_trigger
            if rt["require_change"]:
                e += f"{I*2}<doesRequireRecordChangedToMeetCriteria>true</doesRequireRecordChangedToMeetCriteria>\n"
            e += f"{I*2}<filterLogic>{rt['logic']}</filterLogic>\n" + filt(rt["filters"], I*2)
            e += f"{I*2}<object>{rt['obj']}</object>\n{I*2}<recordTriggerType>{rt['trigger']}</recordTriggerType>\n{I*2}<triggerType>RecordAfterSave</triggerType>\n"
        e += f"{I}</start>\n"
        out.append(e)
        out.append(f"{I}<status>Active</status>\n")

        for (tn, text) in self.templates:
            out.append(f"{I}<textTemplates>\n{I*2}<name>{tn}</name>\n{I*2}<isViewedAsPlainText>true</isViewedAsPlainText>\n{I*2}<text>{escape(text)}</text>\n{I}</textTemplates>\n")

        for v in self.vars:
            e = f"{I}<variables>\n"
            if v["desc"]: e += f"{I*2}<description>{escape(v['desc'])}</description>\n"
            e += f"{I*2}<name>{v['name']}</name>\n{I*2}<dataType>{v['dtype']}</dataType>\n"
            e += f"{I*2}<isCollection>{'true' if v['coll'] else 'false'}</isCollection>\n"
            e += f"{I*2}<isInput>{'true' if v['inp'] else 'false'}</isInput>\n{I*2}<isOutput>{'true' if v['out'] else 'false'}</isOutput>\n"
            if v["obj"]: e += f"{I*2}<objectType>{v['obj']}</objectType>\n"
            if v["scale"] is not None: e += f"{I*2}<scale>{v['scale']}</scale>\n"
            if v["default"] is not None: e += val(v["default"], I*2)
            e += f"{I}</variables>\n"
            out.append(e)

        out.append("</Flow>\n")
        return "".join(out)
