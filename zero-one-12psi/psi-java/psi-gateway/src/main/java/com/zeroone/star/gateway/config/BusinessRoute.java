package com.zeroone.star.gateway.config;

import lombok.AllArgsConstructor;
import lombok.Value;
import org.springframework.http.HttpMethod;
import org.springframework.http.server.PathContainer;

import java.util.EnumSet;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.stream.Collectors;

import static com.zeroone.star.gateway.config.BusinessRoute.Operation.*;

@Value
@AllArgsConstructor
class BusinessRoute {
    enum Operation {
        LOGIN(false), POSTING(false), EDIT(false), UPLOAD(false), BACKUP(false),
        LOOKUP(true), PREVIEW(true), LIVE(true), REPORT(true), PANEL(true), EXPORT(true);

        final boolean readOnly;
        Operation(boolean readOnly) {
            this.readOnly = readOnly;
        }
    }

    // Only these fixed keys can become Sentinel resources. Document IDs and query strings never do.
    enum Area {
        SESSION(LOGIN),
        PURCHASE(POSTING, EDIT, UPLOAD, LOOKUP, LIVE, EXPORT),
        SALE(POSTING, EDIT, UPLOAD, LOOKUP, LIVE, EXPORT),
        WAREHOUSE(POSTING, EDIT, UPLOAD, LOOKUP, LIVE, EXPORT),
        PAYMENT(POSTING, EDIT, UPLOAD, PREVIEW, LOOKUP, LIVE, EXPORT),
        RECEIPT(POSTING, EDIT, UPLOAD, PREVIEW, LOOKUP, LIVE, EXPORT),
        TRANSFER(POSTING, EDIT, UPLOAD, LOOKUP, LIVE, EXPORT),
        WRITEOFF(POSTING, EDIT, UPLOAD, LOOKUP, LIVE, EXPORT),
        FINANCE(POSTING, EDIT, UPLOAD, LOOKUP, LIVE, EXPORT),
        CATALOG(EDIT, UPLOAD, LOOKUP, LIVE, EXPORT),
        SALES_REPORT(REPORT, EXPORT), PURCHASE_REPORT(REPORT, EXPORT),
        STOCK_REPORT(REPORT, EXPORT), FUND_REPORT(REPORT, EXPORT),
        TOTALS(PANEL), TRENDS(PANEL), BALANCES(PANEL), SYSTEM(BACKUP, REPORT);

        final EnumSet<Operation> operations;
        Area(Operation first, Operation... others) {
            operations = EnumSet.of(first, others);
        }
    }

    Area area;
    Operation operation;
    String step;
    boolean waitForCapacity;

    BusinessRoute(Area area, Operation operation) {
        this(area, operation, "", false);
    }

    // Keep the module concurrency cap shared, but do not spend another step's per-user quota.
    String rateKey(String actor) {
        return step + ":" + actor;
    }

    String resource() {
        return "psi." + area + "." + operation;
    }

    String accountResource() {
        return (area == Area.SALE || area == Area.PURCHASE) && (operation == EDIT || operation == POSTING)
                ? resource() + ".account" : resource();
    }

    private static final Pattern POSTING_PATH = Pattern.compile(
            "/(audit|approve|checkout|verification|check|examine|verify|submission|submit-batch|receive|settle"
            + "|saleordersverify|modify-examine-status|examineallots|batch-audit-transfer|for-purchase/[^/]+)$");

    private static final Pattern EXPORT_PATH = Pattern.compile(
            "/(export(/(simple|detail|expense|report)|-[a-z]+|detail|easyexcel|detailexcel|simplefund|detailfund)?"
            + "|bre(info)?-export|saleorderexport(simple|detail))$");
    private static final Pattern UPLOAD_PATH = Pattern.compile(
            "/(import(-preview|-confirm|-bor|fund)?|saleorderimport|upload|addmore)$");

    private static final Pattern POST_QUERY = Pattern.compile(
            "/(purchase-order/supply/(catalog|eligible)|sale/order/(stock-plan|saleorderslist)"
            + "|fund/receipt/(fundreceiptlist|fundreceiptdetail)|verification-sheet/bill/get)");

    static BusinessRoute match(HttpMethod method, PathContainer requestPath) {
        if (method == HttpMethod.OPTIONS || method == HttpMethod.HEAD) return null;
        String path = requestPath.elements().stream()
                .filter(PathContainer.PathSegment.class::isInstance)
                .map(element -> ((PathContainer.PathSegment) element).valueToMatch())
                .collect(Collectors.joining("/", "/", "")).toLowerCase(Locale.ROOT);
        // The gateway also exposes the same endpoints without the service prefix.
        if (path.startsWith("/j3-purchase/") || path.startsWith("/j2-store/")) {
            path = path.substring(path.indexOf('/', 1));
        }
        if (method == HttpMethod.POST && "/login/auth-login".equals(path)) {
            return new BusinessRoute(Area.SESSION, LOGIN);
        }
        if (path.startsWith("/homepage/")) return dashboard(path, method);

        Area area = areaOf(path);
        if (area == null) return null;
        if ((method == HttpMethod.GET || method == HttpMethod.POST) && EXPORT_PATH.matcher(path).find()) {
            return new BusinessRoute(area, EXPORT);
        }
        if (area.operations.contains(REPORT)) {
            return method == HttpMethod.GET ? new BusinessRoute(area, REPORT) : null;
        }
        if (method == HttpMethod.GET || (method == HttpMethod.POST && POST_QUERY.matcher(path).matches())) {
            boolean live = path.endsWith("/stock-plan") || path.endsWith("-preview")
                    || path.startsWith("/inventory/") || path.startsWith("/account/")
                    || path.endsWith("/bill/get") || path.contains("/supply/");
            return new BusinessRoute(area, live ? LIVE : LOOKUP);
        }
        if (method == HttpMethod.POST && (path.equals("/payment-order/import-preview")
                || path.equals("/fund/receipt/import-preview"))) {
            return new BusinessRoute(area, PREVIEW);
        }
        if (UPLOAD_PATH.matcher(path).find()) {
            return new BusinessRoute(area, UPLOAD);
        }
        Matcher posting = POSTING_PATH.matcher(path);
        if (area.operations.contains(POSTING) && posting.find()) {
            boolean wait = "/sale/form/check".equals(path) || "/sale/form/examine".equals(path)
                    || "/purchase-order/audit".equals(path) || "/sale/order/saleordersverify".equals(path);
            return new BusinessRoute(area, POSTING, postingStep(path, posting.group(1)), wait);
        }
        boolean wait = "/sale/form/addsale".equals(path) || "/purchase-order/split".equals(path)
                || "/sale/order/draft".equals(path);
        return new BusinessRoute(area, EDIT, "", wait);
    }

    private static String postingStep(String path, String action) {
        // Always use a finite key. The report and document screens can post the same warehouse change.
        if (action.startsWith("for-purchase/")) return "for-purchase";
        if (path.startsWith("/purchase-order/")) return "order-" + action;
        if (path.startsWith("/sale/return/")) return "return-" + action;
        if (path.startsWith("/verify/")) return "count-" + action;
        if (path.startsWith("/otherin/")) return "entry-" + ("examine".equals(action) ? "audit" : action);
        if (path.startsWith("/otherout/")) return "extry-" + ("examine".equals(action) ? "audit" : action);
        if (path.startsWith("/transfer/report-documents/entry/")) return "entry-audit";
        if (path.startsWith("/transfer/report-documents/extry/")) return "extry-audit";
        if (path.startsWith("/transfer/")) return "swap-audit";
        return action;
    }

    private static BusinessRoute dashboard(String path, HttpMethod method) {
        if (method != HttpMethod.GET) return null;
        if (path.equals("/homepage/system/backup/download")) return new BusinessRoute(Area.SYSTEM, BACKUP);
        if (path.equals("/homepage/system/reconciliation")) return new BusinessRoute(Area.SYSTEM, REPORT);
        if (path.startsWith("/homepage/query-balance/")) return new BusinessRoute(Area.BALANCES, PANEL);
        if (path.startsWith("/homepage/query-overview-") || path.startsWith("/homepage/query-show-")
                || path.startsWith("/homepage/data-overview-")) return new BusinessRoute(Area.TRENDS, PANEL);
        if (path.equals("/homepage/query-data-statistics") || path.equals("/homepage/query-summary-info")) {
            return new BusinessRoute(Area.TOTALS, PANEL);
        }
        return null;
    }

    private static Area areaOf(String path) {
        int end = path.indexOf('/', 1);
        switch (path.substring(1, end < 0 ? path.length() : end)) {
            case "purchase-order": case "purchase-note": case "purchase-return-form": return Area.PURCHASE;
            case "sale": return Area.SALE;
            case "inventory": case "batch": case "serial": case "verify":
            case "transfer": case "otherin": case "otherout": return Area.WAREHOUSE;
            case "payment-order": return Area.PAYMENT;
            case "fund": return Area.RECEIPT;
            case "allot": case "allot-info": return Area.TRANSFER;
            case "verification-sheet": return Area.WRITEOFF;
            case "finance": return Area.FINANCE;
            case "basic_information": case "goods": case "account": return Area.CATALOG;
            case "report": return Area.STOCK_REPORT;
            case "j5-reportmanagement":
                if (path.startsWith("/j5-reportmanagement/purchase") || path.startsWith("/j5-reportmanagement/procurement")) return Area.PURCHASE_REPORT;
                if (path.startsWith("/j5-reportmanagement/sale")) return Area.SALES_REPORT;
                return Area.FUND_REPORT;
            default: return null;
        }
    }
}
