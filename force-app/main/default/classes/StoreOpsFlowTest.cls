/**
 * Deterministic tests for the StoreOps agent Flows.
 *
 * These tests run the real Flows (exactly as Agentforce invokes them) and assert that every
 * business rule is enforced in Flow logic, independently of the LLM:
 * identity verification, inventory math, return windows, final sale, approval thresholds,
 * exchange rules, escalation priority and the automatic approval submission.
 */
@IsTest
private class StoreOpsFlowTest {

    private static final String EMAIL = 'test.customer@example.com';

    // ------------------------------------------------------------------ fixtures
    @TestSetup
    static void setup() {
        Contact c = new Contact(FirstName = 'Test', LastName = 'Customer', Email = EMAIL, StoreOps_Customer_Id__c = 'CUST-T1');
        insert c;

        Map<String, Product__c> p = new Map<String, Product__c>();
        p.put('SONY-XM5',      prod('Sony WH-1000XM5 Headphones', 'SONY-XM5', 'Electronics', 299.99, false, 'sony headphones wh-1000xm5 xm5 noise cancelling'));
        p.put('APPL-APP2',     prod('Apple AirPods Pro (2nd Gen)', 'APPL-APP2', 'Electronics', 249.00, false, 'apple airpods earbuds'));
        p.put('SAMS-TAB-S9',   prod('Samsung Galaxy Tab S9', 'SAMS-TAB-S9', 'Electronics', 449.99, false, 'samsung tablet galaxy'));
        p.put('LOGI-MX3S',     prod('Logitech MX Master 3S Mouse', 'LOGI-MX3S', 'Electronics', 99.99, false, 'logitech mouse'));
        p.put('HH-KTL-ELEC',   prod('Electric Kettle 1.7L', 'HH-KTL-ELEC', 'Household', 49.99, false, 'kettle'));
        p.put('HH-VAC-ROBO',   prod('Robot Vacuum', 'HH-VAC-ROBO', 'Household', 379.99, false, 'robot vacuum'));
        p.put('SO-TEE-BLK-M',  prod('StoreOps Essential Tee Black M', 'SO-TEE-BLK-M', 'Clothing', 24.99, false, 'tee t-shirt black medium'));
        p.put('SO-TEE-BLK-L',  prod('StoreOps Essential Tee Black L', 'SO-TEE-BLK-L', 'Clothing', 24.99, false, 'tee t-shirt black large'));
        p.put('SO-TEE-BLK-XL', prod('StoreOps Essential Tee Black XL', 'SO-TEE-BLK-XL', 'Clothing', 24.99, false, 'tee t-shirt black xl'));
        p.put('SO-JKT-NVY-M',  prod('StoreOps Waterproof Jacket Navy M', 'SO-JKT-NVY-M', 'Clothing', 129.99, false, 'jacket'));
        p.put('SO-HOOD-GRY-M', prod('StoreOps Fleece Hoodie Grey M', 'SO-HOOD-GRY-M', 'Clothing', 59.99, false, 'hoodie'));
        p.put('SO-SWIM-BLU-M', prod('StoreOps Swim Shorts Blue M', 'SO-SWIM-BLU-M', 'Clothing', 34.99, true, 'swim shorts'));
        insert p.values();

        insert new List<Inventory__c>{
            inv(p.get('SONY-XM5'), 'Los Angeles', 12, 2),      // 10 available
            inv(p.get('SONY-XM5'), 'Seattle', 4, 0),
            inv(p.get('SO-TEE-BLK-L'), 'Los Angeles', 6, 1),
            inv(p.get('SO-TEE-BLK-XL'), 'Los Angeles', 3, 3),  // 0 available: reserved units are not sellable
            inv(p.get('SO-TEE-BLK-M'), 'Chicago', 5, 0)
        };

        //                      order#        delivered days ago (null = not delivered)
        List<Customer_Order__c> orders = new List<Customer_Order__c>{
            ord('ORD-T01', c, 10),   // standard return
            ord('ORD-T02', c, 45),   // outside 30-day window
            ord('ORD-T03', c, 5),    // final sale
            ord('ORD-T04', c, 7),    // opened electronics
            ord('ORD-T05', c, 8),    // exchange available
            ord('ORD-T06', c, 8),    // exchange unavailable
            ord('ORD-T07', c, 6),    // refund > $300
            ord('ORD-T08', c, 40),   // defective, outside window
            ord('ORD-T09', c, 20),   // electronics 15-day window
            ord('ORD-T10', c, 9),    // cross-category exchange
            ord('ORD-T11', c, 9),    // exchange price diff > $50
            ord('ORD-T12', c, null)  // shipped, not delivered
        };
        insert orders;
        Map<String, Customer_Order__c> o = new Map<String, Customer_Order__c>();
        for (Customer_Order__c x : orders) o.put(x.Order_Number__c, x);

        insert new List<Order_Item__c>{
            item(o.get('ORD-T01'), p.get('HH-KTL-ELEC'), 49.99),
            item(o.get('ORD-T02'), p.get('SO-HOOD-GRY-M'), 59.99),
            item(o.get('ORD-T03'), p.get('SO-SWIM-BLU-M'), 34.99),
            item(o.get('ORD-T04'), p.get('APPL-APP2'), 249.00),
            item(o.get('ORD-T05'), p.get('SO-TEE-BLK-M'), 24.99),
            item(o.get('ORD-T06'), p.get('SO-TEE-BLK-M'), 24.99),
            item(o.get('ORD-T07'), p.get('HH-VAC-ROBO'), 379.99),
            item(o.get('ORD-T08'), p.get('SAMS-TAB-S9'), 449.99),
            item(o.get('ORD-T09'), p.get('LOGI-MX3S'), 99.99),
            item(o.get('ORD-T10'), p.get('SO-HOOD-GRY-M'), 59.99),
            item(o.get('ORD-T11'), p.get('SO-JKT-NVY-M'), 129.99),
            item(o.get('ORD-T12'), p.get('SONY-XM5'), 299.99)
        };
    }

    private static Product__c prod(String name, String sku, String cat, Decimal price, Boolean finalSale, String kw) {
        return new Product__c(Name = name, SKU__c = sku, Category__c = cat, Price__c = price,
            Returnable__c = !finalSale, Final_Sale__c = finalSale, Search_Keywords__c = kw);
    }
    private static Inventory__c inv(Product__c p, String store, Integer onHand, Integer reserved) {
        return new Inventory__c(Product__c = p.Id, Store_Location__c = store, Quantity_On_Hand__c = onHand,
            Quantity_Reserved__c = reserved, Inventory_Key__c = p.SKU__c + '|' + store);
    }
    private static Customer_Order__c ord(String num, Contact c, Integer deliveredDaysAgo) {
        Customer_Order__c o = new Customer_Order__c(Name = num, Order_Number__c = num, Customer__c = c.Id,
            Customer_Email__c = EMAIL, Order_Date__c = Date.today().addDays(-60), Total_Amount__c = 100,
            Shipping_Method__c = 'Standard', Carrier__c = 'UPS', Tracking_Number__c = 'TRK-' + num);
        if (deliveredDaysAgo == null) {
            o.Order_Status__c = 'Shipped';
            o.Estimated_Delivery_Date__c = Date.today().addDays(2);
        } else {
            o.Order_Status__c = 'Delivered';
            o.Delivery_Date__c = Date.today().addDays(-deliveredDaysAgo);
        }
        return o;
    }
    private static Order_Item__c item(Customer_Order__c o, Product__c p, Decimal price) {
        return new Order_Item__c(Order__c = o.Id, Product__c = p.Id, Quantity__c = 1, Unit_Price__c = price,
            Return_Status__c = 'Not Returned', Line_Key__c = o.Order_Number__c + '-1');
    }

    // ------------------------------------------------------------------ helpers
    private static Flow.Interview run(String flowName, Map<String, Object> inputs) {
        Flow.Interview i = Flow.Interview.createInterview(flowName, inputs);
        i.start();
        return i;
    }
    private static Object out(Flow.Interview i, String name) { return i.getVariableValue(name); }

    private static Flow.Interview processRequest(String orderNum, String sku, String type, String reason, String replacement, String condition) {
        return run('Process_Return_Exchange', new Map<String, Object>{
            'inOrderNumber' => orderNum, 'inCustomerEmail' => EMAIL, 'inSKU' => sku, 'inRequestType' => type,
            'inReason' => reason, 'inReplacementSKU' => replacement, 'inItemCondition' => condition });
    }
    private static Return_Request__c onlyRequest() {
        return [SELECT Status__c, Decision__c, Approval_Required__c, Refund_Amount__c, Request_Type__c, Reason__c,
                       Item_Condition__c, Replacement_Product__c, Price_Difference__c, Order_Item__r.Return_Status__c
                FROM Return_Request__c LIMIT 1];
    }

    // ------------------------------------------------------------------ Get_Order_Details
    @IsTest static void orderDetails_verifiedCustomerGetsDetails() {
        Flow.Interview i = run('Get_Order_Details', new Map<String, Object>{ 'inOrderNumber' => 'ORD-T12', 'inCustomerEmail' => ' TEST.Customer@example.com ' });
        Assert.areEqual(true, out(i, 'outSuccess'));
        Assert.areEqual('Shipped', out(i, 'outOrderStatus'));
        Assert.areEqual('TRK-ORD-T12', out(i, 'outTrackingNumber'));
        Assert.isTrue(((String) out(i, 'outItemSummary')).contains('SONY-XM5'));
    }
    @IsTest static void orderDetails_wrongEmailIsDenied() {
        Flow.Interview i = run('Get_Order_Details', new Map<String, Object>{ 'inOrderNumber' => 'ORD-T12', 'inCustomerEmail' => 'attacker@example.com' });
        Assert.areEqual(false, out(i, 'outSuccess'));
        Assert.isNull(out(i, 'outTrackingNumber'), 'No order data may leak on failed verification');
        Assert.isNull(out(i, 'outItemSummary'));
    }
    @IsTest static void orderDetails_unknownOrderSameMessageAsWrongEmail() {
        Flow.Interview a = run('Get_Order_Details', new Map<String, Object>{ 'inOrderNumber' => 'ORD-9999', 'inCustomerEmail' => EMAIL });
        Flow.Interview b = run('Get_Order_Details', new Map<String, Object>{ 'inOrderNumber' => 'ORD-T12', 'inCustomerEmail' => 'x@example.com' });
        Assert.areEqual(false, out(a, 'outSuccess'));
        Assert.areEqual(out(a, 'outErrorMessage'), out(b, 'outErrorMessage'), 'Prevents order-number enumeration');
    }
    @IsTest static void orderDetails_missingEmailRequired() {
        Flow.Interview i = run('Get_Order_Details', new Map<String, Object>{ 'inOrderNumber' => 'ORD-T12' });
        Assert.areEqual(false, out(i, 'outSuccess'));
        Assert.isTrue(((String) out(i, 'outErrorMessage')).contains('email'));
    }

    // ------------------------------------------------------------------ Check_Inventory
    @IsTest static void inventory_availableIsOnHandMinusReserved() {
        Flow.Interview i = run('Check_Inventory', new Map<String, Object>{ 'inProductSKU' => 'SONY-XM5', 'inStoreLocation' => 'Los Angeles' });
        Assert.areEqual(true, out(i, 'outSuccess'));
        Assert.areEqual(10, ((Decimal) out(i, 'outAvailableQuantity')).intValue());
        Assert.areEqual(true, out(i, 'outInStock'));
        Assert.isTrue(((String) out(i, 'outOtherLocations')).contains('Seattle'));
    }
    @IsTest static void inventory_aliasAndKeywordSearch() {
        Flow.Interview i = run('Check_Inventory', new Map<String, Object>{ 'inProductSKU' => 'Sony headphones', 'inStoreLocation' => 'LA' });
        Assert.areEqual(true, out(i, 'outSuccess'));
        Assert.areEqual('SONY-XM5', out(i, 'outSKU'));
        Assert.areEqual('Los Angeles', out(i, 'outStoreLocation'));
    }
    @IsTest static void inventory_fullyReservedIsOutOfStock() {
        Flow.Interview i = run('Check_Inventory', new Map<String, Object>{ 'inProductSKU' => 'SO-TEE-BLK-XL', 'inStoreLocation' => 'Los Angeles' });
        Assert.areEqual(0, ((Decimal) out(i, 'outAvailableQuantity')).intValue());
        Assert.areEqual(false, out(i, 'outInStock'));
    }
    @IsTest static void inventory_ambiguousKeywordDoesNotGuess() {
        Flow.Interview i = run('Check_Inventory', new Map<String, Object>{ 'inProductSKU' => 'tee', 'inStoreLocation' => 'Los Angeles' });
        Assert.areEqual(false, out(i, 'outSuccess'));
        Assert.isTrue(((String) out(i, 'outErrorMessage')).contains('More than one product'));
    }
    @IsTest static void inventory_unknownSkuAndStore() {
        Flow.Interview a = run('Check_Inventory', new Map<String, Object>{ 'inProductSKU' => 'NOPE-123', 'inStoreLocation' => 'Los Angeles' });
        Assert.areEqual(false, out(a, 'outSuccess'));
        Flow.Interview b = run('Check_Inventory', new Map<String, Object>{ 'inProductSKU' => 'SONY-XM5', 'inStoreLocation' => 'Atlantis' });
        Assert.areEqual(false, out(b, 'outSuccess'));
        Assert.isTrue(((String) out(b, 'outErrorMessage')).contains('not a StoreOps location'));
        Flow.Interview c = run('Check_Inventory', new Map<String, Object>{ 'inProductSKU' => 'SONY-XM5' });
        Assert.areEqual(false, out(c, 'outSuccess'));
    }

    // ------------------------------------------------------------------ Process_Return_Exchange: returns
    @IsTest static void return_standardEligible() {
        Flow.Interview i = processRequest('ORD-T01', 'HH-KTL-ELEC', 'Return', 'changed my mind', null, 'unopened');
        Assert.areEqual('Request Created', out(i, 'outDecision'));
        Assert.areEqual(false, out(i, 'outApprovalRequired'));
        Assert.isTrue(((String) out(i, 'outRequestID')).startsWith('RR-'));
        Return_Request__c r = onlyRequest();
        Assert.areEqual('Submitted', r.Status__c);
        Assert.areEqual(49.99, r.Refund_Amount__c);
        Assert.areEqual('Changed Mind', r.Reason__c);
        Assert.areEqual('Return Requested', r.Order_Item__r.Return_Status__c);
    }
    @IsTest static void return_outsideWindowRejected() {
        Flow.Interview i = processRequest('ORD-T02', 'SO-HOOD-GRY-M', 'Return', 'does not fit', null, 'unopened');
        Assert.areEqual('Rejected', out(i, 'outDecision'));
        Return_Request__c r = onlyRequest();
        Assert.areEqual('Rejected', r.Status__c);
        Assert.areEqual('Not Returned', r.Order_Item__r.Return_Status__c, 'Rejected requests must not change item status');
    }
    @IsTest static void return_finalSaleRejected() {
        Flow.Interview i = processRequest('ORD-T03', 'SO-SWIM-BLU-M', 'Return', 'changed mind', null, 'unopened');
        Assert.areEqual('Rejected', out(i, 'outDecision'));
        Assert.isTrue(((String) out(i, 'outExplanation')).contains('final-sale'));
    }
    @IsTest static void return_openedElectronicsNeedsApproval() {
        Flow.Interview i = processRequest('ORD-T04', 'APPL-APP2', 'Return', 'changed mind', null, 'opened');
        Assert.areEqual('Pending Approval', out(i, 'outDecision'));
        Assert.areEqual(true, out(i, 'outApprovalRequired'));
        Assert.areEqual(false, out(i, 'outEscalationRecommended'));
        Assert.areEqual('Pending Review', onlyRequest().Status__c);
    }
    @IsTest static void return_unknownConditionElectronicsTreatedAsOpened() {
        Flow.Interview i = processRequest('ORD-T04', 'APPL-APP2', 'Return', 'changed mind', null, null);
        Assert.areEqual(true, out(i, 'outApprovalRequired'), 'Fail safe: unverified electronics need a human');
    }
    @IsTest static void return_over300NeedsApprovalAndEscalation() {
        Flow.Interview i = processRequest('ORD-T07', 'HH-VAC-ROBO', 'Return', 'no longer needed', null, 'unopened');
        Assert.areEqual('Pending Approval', out(i, 'outDecision'));
        Assert.areEqual(true, out(i, 'outApprovalRequired'));
        Assert.areEqual(true, out(i, 'outEscalationRecommended'));
        Assert.areEqual(379.99, (Decimal) out(i, 'outRefundAmount'));
    }
    @IsTest static void return_defectiveOutsideWindowGoesToReview() {
        Flow.Interview i = processRequest('ORD-T08', 'SAMS-TAB-S9', 'Return', 'screen is defective', null, null);
        Assert.areEqual('Pending Approval', out(i, 'outDecision'));
        Assert.areEqual(true, out(i, 'outEscalationRecommended'), '$449.99 is high value');
        Assert.areEqual('Defective', onlyRequest().Reason__c);
    }
    @IsTest static void return_electronicsUse15DayWindow() {
        Flow.Interview i = processRequest('ORD-T09', 'LOGI-MX3S', 'Return', 'changed mind', null, 'unopened');
        Assert.areEqual('Rejected', out(i, 'outDecision'));
        Assert.isTrue(((String) out(i, 'outExplanation')).contains('15-day'));
    }
    @IsTest static void return_notDeliveredNotEligible() {
        Flow.Interview i = processRequest('ORD-T12', 'SONY-XM5', 'Return', 'changed mind', null, 'unopened');
        Assert.areEqual('Not Eligible Yet', out(i, 'outDecision'));
        Assert.areEqual(0, [SELECT COUNT() FROM Return_Request__c]);
    }
    @IsTest static void return_duplicateRequestBlocked() {
        processRequest('ORD-T01', 'HH-KTL-ELEC', 'Return', 'changed mind', null, 'unopened');
        Flow.Interview i = processRequest('ORD-T01', 'HH-KTL-ELEC', 'Return', 'changed mind', null, 'unopened');
        Assert.areEqual('Rejected', out(i, 'outDecision'));
        Assert.areEqual(1, [SELECT COUNT() FROM Return_Request__c]);
    }
    @IsTest static void return_securityAndValidation() {
        Flow.Interview wrongEmail = run('Process_Return_Exchange', new Map<String, Object>{
            'inOrderNumber' => 'ORD-T01', 'inCustomerEmail' => 'someone.else@example.com', 'inSKU' => 'HH-KTL-ELEC', 'inRequestType' => 'Return', 'inReason' => 'x' });
        Assert.areEqual(false, out(wrongEmail, 'outSuccess'));
        Flow.Interview wrongItem = processRequest('ORD-T01', 'SONY-XM5', 'Return', 'changed mind', null, 'unopened');
        Assert.areEqual(false, out(wrongItem, 'outSuccess'));
        Flow.Interview missing = run('Process_Return_Exchange', new Map<String, Object>{ 'inOrderNumber' => 'ORD-T01' });
        Assert.areEqual('Error', out(missing, 'outDecision'));
        Assert.areEqual(0, [SELECT COUNT() FROM Return_Request__c]);
    }

    // ------------------------------------------------------------------ Process_Return_Exchange: exchanges
    @IsTest static void exchange_availableSizeCreated() {
        Flow.Interview i = processRequest('ORD-T05', 'SO-TEE-BLK-M', 'Exchange', 'too small', 'SO-TEE-BLK-L', 'unopened');
        Assert.areEqual('Request Created', out(i, 'outDecision'));
        Return_Request__c r = onlyRequest();
        Assert.areEqual('Exchange', r.Request_Type__c);
        Assert.areEqual('Wrong Size', r.Reason__c);
        Assert.isNotNull(r.Replacement_Product__c);
        Assert.areEqual('Exchange Requested', r.Order_Item__r.Return_Status__c);
    }
    @IsTest static void exchange_unavailableSizeExplained() {
        Flow.Interview i = processRequest('ORD-T06', 'SO-TEE-BLK-M', 'Exchange', 'too small', 'SO-TEE-BLK-XL', 'unopened');
        Assert.areEqual('Unavailable', out(i, 'outDecision'));
        Assert.areEqual(0, [SELECT COUNT() FROM Return_Request__c]);
    }
    @IsTest static void exchange_crossCategoryRejected() {
        Flow.Interview i = processRequest('ORD-T10', 'SO-HOOD-GRY-M', 'Exchange', 'changed mind', 'SONY-XM5', 'unopened');
        Assert.areEqual('Rejected', out(i, 'outDecision'));
    }
    @IsTest static void exchange_priceDifferenceOver50NeedsApproval() {
        Flow.Interview i = processRequest('ORD-T11', 'SO-JKT-NVY-M', 'Exchange', 'wrong size', 'SO-TEE-BLK-L', 'unopened');
        Assert.areEqual('Pending Approval', out(i, 'outDecision'));
        Assert.areEqual(-105.00, onlyRequest().Price_Difference__c);
    }

    // ------------------------------------------------------------------ approval workflow
    @IsTest static void approvalRequired_isSubmittedToApprovalProcess() {
        Test.startTest();
        processRequest('ORD-T07', 'HH-VAC-ROBO', 'Return', 'no longer needed', null, 'unopened');
        Test.stopTest();
        Return_Request__c r = [SELECT Id, Approval_Routing_Error__c FROM Return_Request__c LIMIT 1];
        Integer pending = [SELECT COUNT() FROM ProcessInstance WHERE TargetObjectId = :r.Id AND Status = 'Pending'];
        Assert.areEqual(1, pending, 'Routing error (if any): ' + r.Approval_Routing_Error__c);
    }
    @IsTest static void standardReturn_isNotSubmittedForApproval() {
        processRequest('ORD-T01', 'HH-KTL-ELEC', 'Return', 'changed mind', null, 'unopened');
        Return_Request__c r = [SELECT Id FROM Return_Request__c LIMIT 1];
        Assert.areEqual(0, [SELECT COUNT() FROM ProcessInstance WHERE TargetObjectId = :r.Id]);
    }

    // ------------------------------------------------------------------ Escalate_To_Case
    @IsTest static void escalate_createsCaseInQueueWithContext() {
        Flow.Interview i = run('Escalate_To_Case', new Map<String, Object>{
            'inCustomerEmail' => EMAIL, 'inOrderNumber' => 'ORD-T07', 'inIssueType' => 'Human Requested',
            'inDescription' => 'Customer asked to speak with a person about a return.', 'inPriority' => 'low',
            'inReasonForEscalation' => 'Customer explicitly requested a human.' });
        Assert.areEqual(true, out(i, 'outSuccess'));
        Assert.isNotNull(out(i, 'outCaseNumber'));
        Case c = [SELECT Priority, Status, ContactId, Owner.Name, Related_Order_Number__c, Escalated_By_Agent__c FROM Case LIMIT 1];
        Assert.areEqual('Low', c.Priority);
        Assert.areEqual('New', c.Status);
        Assert.isNotNull(c.ContactId);
        Assert.areEqual('StoreOps Escalations', c.Owner.Name);
        Assert.areEqual('ORD-T07', c.Related_Order_Number__c);
        Assert.isTrue(c.Escalated_By_Agent__c);
    }
    @IsTest static void escalate_fraudAlwaysHighPriority() {
        Flow.Interview i = run('Escalate_To_Case', new Map<String, Object>{
            'inCustomerEmail' => EMAIL, 'inIssueType' => 'Fraud', 'inPriority' => 'Low',
            'inDescription' => 'Customer reports an order they did not place.', 'inReasonForEscalation' => 'Unauthorized purchase allegation' });
        Assert.areEqual('High', out(i, 'outPriority'));
    }
    @IsTest static void escalate_requiresDescription() {
        Flow.Interview i = run('Escalate_To_Case', new Map<String, Object>{ 'inCustomerEmail' => EMAIL });
        Assert.areEqual(false, out(i, 'outSuccess'));
        Assert.areEqual(0, [SELECT COUNT() FROM Case]);
    }

    // ------------------------------------------------------------------ Get_Return_Status
    @IsTest static void returnStatus_verifiedLookup() {
        Flow.Interview created = processRequest('ORD-T01', 'HH-KTL-ELEC', 'Return', 'changed mind', null, 'unopened');
        String rr = (String) out(created, 'outRequestID');
        Flow.Interview ok = run('Get_Return_Status', new Map<String, Object>{ 'inRequestID' => rr, 'inCustomerEmail' => EMAIL });
        Assert.areEqual('Submitted', out(ok, 'outStatus'));
        Flow.Interview denied = run('Get_Return_Status', new Map<String, Object>{ 'inRequestID' => rr, 'inCustomerEmail' => 'x@example.com' });
        Assert.areEqual(false, out(denied, 'outSuccess'));
        Assert.isNull(out(denied, 'outStatus'));
    }
}
