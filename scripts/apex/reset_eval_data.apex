// Deletes records created by agent/evaluation runs. Run as a System Administrator.
// Order items are reset to their baseline Return_Status__c by re-running scripts/load_data.sh.
List<Return_Request__c> rr = [SELECT Id FROM Return_Request__c];
for (ProcessInstanceWorkitem wi : [SELECT Id FROM ProcessInstanceWorkitem WHERE ProcessInstance.TargetObjectId IN :rr]) {
    Approval.ProcessWorkitemRequest req = new Approval.ProcessWorkitemRequest();
    req.setWorkitemId(wi.Id);
    req.setAction('Removed');
    Approval.process(req);
}
List<Case> cases = [SELECT Id FROM Case WHERE Escalated_By_Agent__c = true];
delete cases;
delete rr;
System.debug('Deleted ' + rr.size() + ' return requests and ' + cases.size() + ' agent cases.');
