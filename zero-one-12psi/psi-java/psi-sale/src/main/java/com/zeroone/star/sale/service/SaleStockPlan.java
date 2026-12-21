package com.zeroone.star.sale.service;

import com.zeroone.star.project.dto.j4.sale.SaleDTO;
import com.zeroone.star.project.dto.j4.sale.SaleInfoDTO;
import lombok.Data;
import lombok.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;

/** Read-only suggestions. Only a reviewed sale moves stock. Quantities in room are base units. */
@Service
public class SaleStockPlan {
    private final JdbcTemplate db;
    private static final BigDecimal ZERO = BigDecimal.ZERO;

    public SaleStockPlan(JdbcTemplate db) { this.db = db; }

    @Data public static class Need {
        private String goods, attr, unit, warehouse;
        private BigDecimal nums;
    }
    @Value public static class Pick {
        String warehouse, name;
        BigDecimal nums;
    }
    @Data public static class Plan {
        private List<Pick> picks = new ArrayList<>();
        private List<Pick> moves = new ArrayList<>();
        private BigDecimal available = ZERO, shortage;
        private boolean batch, serial, service;
        private String warning, shortageReason;
    }
    private static String text(Object x) { return x == null ? "" : x.toString(); }
    private static BigDecimal qty(Object x) { return x == null ? ZERO : new BigDecimal(text(x)); }
    private static boolean flag(Object value) { return Boolean.TRUE.equals(value) || "1".equals(text(value)); }
    private static List<String> sku(Object goods, Object attr) { return Arrays.asList(text(goods), text(attr)); }

    public void attach(String frame, List<Map<String,Object>> rows) {
        List<Need> needs = new ArrayList<>();
        for (Map<String,Object> row : rows) {
            Need n = new Need();
            n.goods = text(row.get("goods"));
            n.unit = text(row.get("unit"));
            n.attr = text(row.get("attr"));
            n.warehouse = text(row.get("warehouse"));
            n.nums = qty(row.get("available")).max(ZERO);
            needs.add(n);
        }
        List<Plan> plans = plan(frame, needs, null);
        for (int i=0; i<plans.size(); i++) rows.get(i).put("plan",plans.get(i));
    }

    // Called after taking the sell write lock. Do not count the document being edited twice.
    void checkDraft(SaleDTO sale) {
        List<Need> needs = new ArrayList<>();
        for (SaleInfoDTO line : sale.getItems()) {
            Need n = new Need();
            n.goods = line.getGoods();
            n.attr = line.getAttr();
            n.unit = line.getUnit();
            n.nums = line.getNums();
            n.warehouse = line.getWarehouse();
            needs.add(n);
        }
        for (Plan p : plan(sale.getFrame(), needs, text(sale.getId()))) {
            if (p.warning != null) throw new IllegalArgumentException(p.warning);
            if (!p.moves.isEmpty() || p.shortage.signum() > 0)
                throw new IllegalArgumentException("所选仓库可发数量不足，请返回销售订单刷新配货，或减少本次数量");
        }
    }

    private static class Bin {
        String id, name;
        BigDecimal free;
        boolean invalid, reserved, allocated;
        Bin(String id, String name, BigDecimal free) {
            this.id = id; this.name = name; this.free = free;
        }
    }

    // Only an administrator may see why stock outside the order's organization is excluded.
    List<Plan> preview(String frame, List<Need> needs, boolean admin) {
        List<Plan> plans = plan(frame, needs, null);
        if (!admin) return plans;
        Set<String> missing = new TreeSet<>();
        for (int i=0; i<plans.size(); i++)
            if ("NO_STOCK".equals(plans.get(i).shortageReason)) missing.add(needs.get(i).goods);
        if (missing.isEmpty()) return plans;

        List<Object> params = new ArrayList<>(missing);
        params.add(frame);
        Map<List<String>,String> reasons = new HashMap<>();
        for (Map<String,Object> row : db.queryForList(
                "SELECT g.id AS goods,r.attr,w.id AS warehouse FROM room r JOIN goods g ON g.id=r.goods "
                +"LEFT JOIN warehouse w ON w.id=r.warehouse AND TRIM(w.name)<>'' WHERE r.goods IN ("
                +String.join(",",Collections.nCopies(missing.size(),"?"))+") AND r.nums>0 "
                +"AND (w.id IS NULL OR w.frame IS NULL OR w.frame NOT IN ('0',?))",params.toArray())) {
            List<String> key = sku(row.get("goods"),row.get("attr"));
            if (row.get("warehouse")==null) reasons.put(key,"MISSING_WAREHOUSE");
            else reasons.putIfAbsent(key,"OTHER_ORG");
        }
        for (int i=0; i<plans.size(); i++) {
            Plan p = plans.get(i);
            Need n = needs.get(i);
            if ("NO_STOCK".equals(p.shortageReason))
                p.shortageReason = reasons.getOrDefault(sku(n.goods,n.attr), p.shortageReason);
        }
        return plans;
    }

    List<Plan> plan(String frame, List<Need> needs, String exclude) {
        if (needs.isEmpty()) return Collections.emptyList();
        Set<String> goods = new TreeSet<>();
        List<Plan> plans = new ArrayList<>();
        for (Need n : needs) {
            if (n == null || text(n.goods).isEmpty() || n.nums == null || n.nums.signum()<0 ||
                n.nums.stripTrailingZeros().scale()>4) throw new IllegalArgumentException("请检查商品和数量");
            n.warehouse = text(n.warehouse).trim();
            goods.add(n.goods);
            Plan plan = new Plan();
            plan.shortage = n.nums;
            plans.add(plan);
        }
        Map<String,String> names = new LinkedHashMap<>();
        db.queryForList("SELECT id,name FROM warehouse WHERE (frame=? OR frame='0') AND TRIM(name)<>'' ORDER BY number,id",frame)
            .forEach(w -> names.put(text(w.get("id")),text(w.get("name"))));
        for (Need n : needs) if (!n.warehouse.isEmpty() && !names.containsKey(n.warehouse))
            throw new IllegalArgumentException("指定仓库不可用，请改用自动配货或本组织仓库");
        String in = " IN (" + String.join(",",Collections.nCopies(goods.size(),"?")) + ")";
        Map<String,Map<String,Object>> products = new HashMap<>();
        db.queryForList("SELECT id,unit,units,type,batch,serial FROM goods WHERE id"+in,goods.toArray())
            .forEach(row -> products.put(text(row.get("id")),row));
        List<Object> params = new ArrayList<>(goods);
        params.add(frame);
        String lock = exclude == null ? "" : " FOR UPDATE";
        Map<List<String>,Map<String,Bin>> stock = new HashMap<>();
        for (Map<String,Object> row : db.queryForList(
                "SELECT g.id AS goods,r.attr,w.id AS warehouse,r.nums FROM room r JOIN warehouse w ON w.id=r.warehouse "
                +"JOIN goods g ON g.id=r.goods "
                +"WHERE r.goods"+in+" AND w.frame IN ('0',?) AND TRIM(w.name)<>'' ORDER BY r.goods,r.warehouse,r.id"+lock,params.toArray())) {
            String id = text(row.get("warehouse"));
            Map<String,Bin> bins = stock.computeIfAbsent(sku(row.get("goods"),row.get("attr")),key -> new TreeMap<>());
            Bin duplicate = bins.putIfAbsent(id,new Bin(id,names.get(id),qty(row.get("nums")).max(ZERO)));
            if (duplicate!=null) duplicate.invalid=true;
        }
        // A saved or checked sale already needs its physical quantities. Posted sales have debited room.
        params.add(text(exclude));
        for (Map<String,Object> row : db.queryForList(
                "SELECT g.id AS goods,i.attr,i.unit,w.id AS warehouse,i.nums FROM sell_info i JOIN sell s ON s.id=i.pid JOIN goods g ON g.id=i.goods "
                +"JOIN warehouse w ON w.id=i.warehouse WHERE i.goods"+in+" AND w.frame IN ('0',?) AND TRIM(w.name)<>'' "
                +"AND s.examine=0 AND s.id<>?"+lock,params.toArray())) {
            Bin bin = stock.getOrDefault(sku(row.get("goods"),row.get("attr")),Collections.emptyMap())
                .get(text(row.get("warehouse")));
            if (bin == null) continue;
            try {
                BigDecimal rate = SalePostingService.radix(products.get(text(row.get("goods"))),text(row.get("unit")));
                BigDecimal held = qty(row.get("nums")).max(ZERO).multiply(rate);
                if (held.signum()>0 && bin.free.signum()>0) bin.reserved=true;
                bin.free = bin.free.subtract(held).max(ZERO);
            } catch (IllegalArgumentException invalidUnit) { bin.invalid = true; }
        }

        // Allocate explicit dispatch points first, then flexible lines. Only then suggest transfers.
        for (int pass=0; pass<3; pass++) {
            for (int i=0; i<needs.size(); i++) {
                Need n = needs.get(i);
                Plan p = plans.get(i);
                boolean fixed = !n.warehouse.isEmpty();
                if (p.warning!=null || p.shortage.signum()==0 || (pass==1)==fixed) continue;
                Map<String,Object> product = products.get(n.goods);
                if (product==null) { p.warning="商品已不可用"; continue; }
                p.batch=flag(product.get("batch")); p.serial=flag(product.get("serial"));
                p.service=flag(product.get("type"));
                if (p.service) {
                    if (names.isEmpty()) { p.warning="没有可用仓库资料"; continue; }
                    String id=fixed ? n.warehouse : names.keySet().iterator().next();
                    p.picks.add(new Pick(id,names.get(id),p.shortage));
                    p.shortage=ZERO;
                    continue;
                }
                BigDecimal rate;
                try { rate = SalePostingService.radix(product,text(n.unit)); }
                catch (IllegalArgumentException invalidUnit) { p.warning=invalidUnit.getMessage(); continue; }
                List<Bin> bins = new ArrayList<>(stock.getOrDefault(sku(n.goods,n.attr),Collections.emptyMap()).values());
                if (bins.stream().anyMatch(b -> b.invalid)) {
                    p.warning="库存记录重复或待出库单位异常，请核对库存"; continue;
                }
                bins.sort(Comparator.comparing((Bin b) -> b.free).reversed().thenComparing(b -> b.id));
                boolean previousLine = bins.stream().anyMatch(b -> b.allocated);
                for (Bin bin : bins) {
                    if (pass==0 && !bin.id.equals(n.warehouse) || pass==2 && bin.id.equals(n.warehouse)) continue;
                    BigDecimal available = bin.free.divide(rate,4,RoundingMode.DOWN);
                    if (pass!=2) p.available=p.available.add(available);
                    BigDecimal take = p.shortage.min(available);
                    if (take.signum()==0) continue;
                    BigDecimal base = take.multiply(rate);
                    if (base.stripTrailingZeros().scale()>4 || (p.serial && base.stripTrailingZeros().scale()>0)) {
                        p.warning="请按商品换算率和序列号要求调整数量"; break;
                    }
                    bin.allocated = true;
                    bin.free = bin.free.subtract(base);
                    p.shortage = p.shortage.subtract(take);
                    (pass==2 ? p.moves : p.picks).add(new Pick(bin.id,bin.name,take));
                }
                if (p.warning==null && p.shortage.signum()>0 && p.picks.isEmpty() && p.moves.isEmpty() && pass!=0) {
                    if (previousLine) p.shortageReason="IN_ORDER";
                    else if (bins.stream().anyMatch(b -> b.reserved)) p.shortageReason="RESERVED";
                    else p.shortageReason="NO_STOCK";
                }
            }
        }
        return plans;
    }
}
