# Domain Knowledge - Cross-Border Operating Models

This file explains common cross-border business units, operating models, and acronyms used across the team. It is intended as shared context for briefing, meeting-prep, and analysis workflows.

---

## SIP (Shopee International Platform)

### Overview

SIP is a cross-border seller program where import-market buyers purchase items listed through SIP import shops. SIP helps bridge export-market sellers and import-market buyers through pricing, logistics, and operational support.

### The 2-Order System

SIP acts as a purchase agent for import-market buyers. The typical order flow is:

1. Buyer in an import market places an order on the SIP import shop.
2. SIP uses a dummy buyer account to place a matching order on the seller's export shop.
3. Seller ships to SIP.
4. SIP handles cross-border logistics and delivery to the buyer.

This 2-order design creates operating constraints:

- Seller vouchers: the dummy account may have voucher-collection limits.
- Pricing: SIP sets the import listing price based on export settlement price plus markup.
- Returns and customer service: SIP handles CS and returns on behalf of the buyer.

### SIP Standalone P&L

- Seller standalone P&L = revenue from SIP margin minus logistics, marketing, and operational costs.
- MP PC2 = marketplace profit from ads and commissions on SIP orders.
- Total P&L = seller standalone P&L plus MP PC2 plus SLS contribution.

When reviewing SIP economics, distinguish seller-level profitability from total ecosystem profitability. Positive total P&L can mask losses at the seller standalone level.

### Direct Selling vs SIP

In the Direct model, sellers sell directly to import-market buyers through Global Seller Center.

Key differences:

- Seller owns the shop.
- Seller sets prices and manages listings.
- SIP may still provide logistics support through SLS.
- Direct sellers pay commission, ads, and fees similar to local marketplace sellers.

Useful comparison areas:

- Direct take rate vs local marketplace take rate.
- Mandatory commissions vs optional commissions.
- Transaction fees.
- Paid ads.
- Operational ownership and risk.

### SIP x LFF (Consignment Model)

SIP x LFF is a consignment-style model where SIP sources SKUs from SEA sellers and holds inventory in local FBS warehouses.

Key mechanics:

- Seller retains ownership until sale.
- Unsold inventory may be returned to seller.
- Local fulfillment can improve delivery speed and buyer experience.
- Unsold or slow-moving inventory creates blackstock and return/disposal risk.

Key operating questions:

- Who owns inventory risk?
- Who bears return or disposal cost?
- How is blackstock reflected in P&L?
- How does this compare with existing local fulfillment models?

---

## Swarm

### Overview

Swarm is an ERP-integrated seller incubation program for cross-border sellers. It works with ERP partners such as JST and WDT to help sellers manage pricing, marketing, fulfillment, and listing operations.

### Model

- Sellers set settlement prices.
- Swarm controls listing prices through markup.
- ERP integrations support operational scaling.
- The program focuses on incubating sellers and improving SKU performance.

### Key Metrics

- Active sellers: sellers with active listings, not just leads or onboarded sellers.
- Active SKUs: SKUs currently listed and available for sale.
- SKU efficiency: ADO per active SKU.
- UE: per-order profit or loss.
- Incubation vs mature SKUs: new SKUs may require investment; mature SKUs should move toward breakeven or profitability.

### Seller Funnel

Typical funnel:

```text
Leads -> Onboarded sellers -> Active sellers -> Productive sellers
```

Important distinction:

- Leads indicate interest.
- Onboarded sellers have opened or configured shops.
- Active sellers have live listings.
- Productive sellers generate meaningful order volume.

### ERP Partners

- JST: major ERP partner.
- WDT: another ERP partner.
- Other fulfillment or ERP partners may support specific seller pools or markets.

---

## SCS / Lovito

### SCS (Shopee Choice)

SCS is a curated selection program where Shopee may source, manage, and operate selected inventory or assortment.

Common operating considerations:

- Inventory ownership.
- Marketing investment.
- Local fulfillment.
- Blackstock risk.
- P&L accountability.
- Assortment quality and buyer relevance.

### Lovito

Lovito is a fashion brand operated under the SCS-related operating model.

Common review areas:

- Breakeven timing.
- Growth pace.
- Average basket size.
- Market-specific assortment.
- Design freshness.
- Brand or IP collaborations.

---

## Pricing Mechanics

### SIP Pricing

Key terms:

- Listing price: price shown to the import-market buyer.
- Settlement price: price received by the export-market seller.
- SIP margin: gap between listing price and settlement price, used to fund marketing, logistics, and operating costs.

When reviewing pricing, clarify whether figures refer to pre-discount listing price, post-discount listing price, seller settlement, or platform-funded subsidy.

### Incubation vs Mature SKU Pricing

- Incubation SKUs: new SKUs where investment may be used to grow demand.
- Mature SKUs: established SKUs that should trend toward UE-positive or breakeven economics.

Useful review areas:

- UE breakdown.
- Marketing investment period.
- Expected incubation duration.
- Path to breakeven.
- Criteria for continuing or stopping investment.

### Admin Fees / Seller Charges

Seller charges may include:

- Commission.
- Transaction fees.
- Service fees.
- Logistics charges.
- Ads or paid marketing.

When comparing models, separate mandatory charges from optional monetization such as ads.

---

## Logistics Models

### SLS (Shopee Logistics Service)

SLS is Shopee-managed cross-border shipping.

It may include:

- First-mile pickup.
- Cross-border transit.
- Customs clearance.
- Last-mile delivery.

Key metrics:

- CPO: cost per order.
- BWT: buyer wait time.
- EDT/EDD: estimated delivery time/date.

### LFF (Last-mile Local Fulfillment)

LFF means stock is held in local import-market warehouses.

Benefits:

- Faster delivery.
- Better buyer experience.
- Potentially higher conversion.

Risks:

- Inventory holding cost.
- Blackstock.
- Return or disposal cost.
- Forecasting and replenishment complexity.

### FBS (Fulfilled by Shopee)

FBS means the seller sends stock to a Shopee warehouse and Shopee handles fulfillment.

Common review areas:

- FBS penetration.
- FBS tag availability.
- Seller eligibility.
- Cost and delivery performance.
- Comparison with marketplace or competitor fulfillment options.

### 3PF (Third-Party Fulfillment)

3PF refers to external fulfillment providers. It may be used in markets where Shopee-owned warehouse coverage is limited or where third-party providers offer better operating coverage.

### Key Warehouses

- NNWH: Nanning Warehouse, a major China cross-border hub.
- Anbo: alternative warehouse option.

When comparing warehouses, review CPO, BWT, capacity, reliability, and seller coverage.

---

## Cross-Program Comparison Areas

When reviewing a new initiative, compare it against existing operating models:

| Topic | Useful comparison |
|---|---|
| SIP LFF | SCS LFF or other consignment/local fulfillment models |
| Swarm UE | Existing CNSIP or cross-border UE benchmarks |
| Direct take rate | Local marketplace take rate |
| CB FBS penetration | Local marketplace or competitor FBS penetration |
| SIP seller fees | Local seller fees and cross-border seller charges |
| New warehouse CPO | Existing warehouse CPO and BWT |
| KR performance | JP or adjacent market performance |

Common comparison dimensions:

- Operating ownership.
- P&L ownership.
- Inventory risk.
- Logistics cost.
- Seller monetization.
- Buyer experience.
- Scalability.
- Cross-team dependencies.

---

## Domain Glossary

- **SIP** = Shopee International Platform; cross-border seller program.
- **CNSIP / CNLS** = China-origin cross-border programs.
- **Swarm** = ERP-integrated seller incubation program.
- **JST / WDT** = ERP partners used by some seller programs.
- **SCS** = Shopee Choice.
- **Lovito** = Fashion brand under the SCS-related operating model.
- **FBS** = Fulfilled by Shopee.
- **LFF** = Last-mile Local Fulfillment.
- **SLS** = Shopee Logistics Service.
- **3PF** = Third-party fulfillment.
- **NNWH** = Nanning Warehouse.
- **Anbo** = Alternative warehouse option.
- **ADO** = Average Daily Orders.
- **ADG / ADGMV** = Average Daily GMV.
- **Take rate** = Commission plus ads plus fees as a percentage of GMV.
- **PC2** = Profit contribution metric.
- **UE** = Unit Economics.
- **PPO** = Profit Per Order.
- **NPC** = Net Price Competitiveness.
- **SOB** = Share of Business.
- **RR** = Run Rate versus target.
- **CPO** = Cost Per Order.
- **BWT** = Buyer Wait Time.
- **BS%** = Blackstock percentage.
- **CIR** = Cost-to-Income Ratio.
- **Mall vs MP** = Mall brands versus marketplace open sellers.
- **Direct vs SIP** = Direct selling versus platform-assisted SIP model.
- **PRM** = Platform marketing.
- **AMS** = Ads Management System.
- **KAM** = Key Account Manager.
- **RM** = Relationship Manager.
- **SPX** = Shopee Express.
- **CC** = Customs Clearance.
- **EDT / EDD** = Estimated Delivery Time / Estimated Delivery Date.
- **FSC** = Fuel Surcharge.
- **IP** = Brand collaborations or intellectual property collaborations.
- **KOL** = Key Opinion Leader / influencer collaborations.
