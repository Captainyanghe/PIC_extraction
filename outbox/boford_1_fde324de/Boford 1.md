---
source_file: "Boford 1.pdf"
job_id: "boford_1_fde324de"
sha256: "fde324dea36446d4b4df8086e09508bdc2581dea0a1d09610b648975b36b0700"
total_pages: 9
document_count: 5
skipped_pages: [8]
qa_status: "warning"
parser_version: "pic-v2.0.0"
---

# Boford 1 — 单据提取报告

## 0. 单据包总览
| Doc ID | 单据类型 | 单据号 | 页码 | 核心汇总 | QA 状态 |
|---|---|---|---|---|---|
| `d01` | `sea_waybill` *(DRAFT)* | `MEDUAAR29572` | p1–p3 | 2 柜 | PASS |
| `d02` | `supplier_invoice` | `INV-0227-26-55` | p4 | 5 行 / USD 71820.25 | PASS (容差) |
| `d03` | `packing_list` | `INV-0227-26-55` | p5–p6 | 5 项 | PASS |
| `d04` | `factory_pack_declaration` | `—` | p7 | 2 柜 / 3846 CTNS / 31866 PCS / 132.28 CBM | PASS |
| `d05` | `ht_invoice` | `93026` | p9 | 6 行 / USD 97675.53 | PASS (容差) |

> **跳过空白/模板页**：`p8`（`blank_template` / `factory_pack_declaration`）

---

## [d01] sea_waybill — MEDUAAR29572 [DRAFT] (p1–p3)

- **Freight**: `Freight Collect`
- **Buyer / Consignee**: `OXO INTERNATIONAL LTD`
  - **Address (EN)**: 201 E. MAIN ST. SUITE 300, EL PASO, TX 79901
- **Notify Party 1**: `EXPEDITORS INTERNATIONAL OF WASHINGTON, INC.`
  - **Address (EN)**: 6005 FREEPORT AVENUE, SUITE 102, MEMPHIS, TN 38141 USA
  - **Contacts**: Tel `901-362-9771`
- **Notify Party 2**: `OXO INTERNATIONAL LTD`
  - **Address (EN)**: 201 E. MAIN ST. SUITE 300, EL PASO, TEXAS 79901 UNITED STATES
  - **Contacts**: Tel `915-225-8000` | Fax `915-225-8003`
- **Shipment**: Carrier: `{'name': 'MEDITERRANEAN SHIPPING COMPANY S.A.', 'address': '12-14, chemin Rieu, 1208 GENEVA, Switzerland', 'website': 'www.msc.com', 'lloyds_imo_no': '9839296'}` | Vessel: `MSC NELA` | Booking#: `181AY0266689142A1` | POL: `YANTIAN, CHINA` | POD: `LONG BEACH, UNITED STATES` | Delivery: `Arlington, TN, UNITED STATES - Door`

### Container 1: `TXGU7190507` (Seal: `FJ28938968` | Size: `40' HIGH CUBE`)
- Cartons: `958`
| Seq | Page | PO# | Line | Item No. | Description | HTS | Cartons | Qty | G.W. (kg) | CBM |
|---:|---:|---|---:|---|---|---|---:|---:|---:|---:|
| 1 | 2 | 232001 | — | `23134000N4` | OXO SW SUCTION FOGLESS MIRROR | `3924900000` | 494 | 8892 | 4258.280 | — |
| 2 | 2 | 232001 | — | `23227000N1` | OXO SW SUCTION HOOK | `3924900000` | 252 | 9072 | 1585.080 | — |
| 3 | 2 | 232001 | — | `23166700N3` | OXO SW STRONGHOLD SUCTION SOAP DISH | `3924900000` | 212 | 5088 | 1318.640 | — |

### Container 2: `FFAU2505695` (Seal: `FJ28940219` | Size: `40' HIGH CUBE`)
- Cartons: `2888`
| Seq | Page | PO# | Line | Item No. | Description | HTS | Cartons | Qty | G.W. (kg) | CBM |
|---:|---:|---|---:|---|---|---|---:|---:|---:|---:|
| 4 | 3 | 232001 | — | `13206100V1` | OXO GG SUCTION CORNER BASKET | `3924900000` | — | — | — | — |
| 5 | 3 | 232001 | — | `23134000N4` | OXO SW SUCTION FOGLESS MIRROR | `3924900000` | — | — | — | — |

---

## [d02] supplier_invoice — INV-0227-26-55 (p4)

- **Date**: `SEP 02, 2026` | **Currency**: `USD` | **Incoterm**: `FOB YANTIAN` | **Payment**: `T/T - 90 DAYS AFTER SHIPMENT`
- **Seller / Shipper**: `BOFORD CREATION LIMITED`（`本創有限公司`）
  - **Address (EN)**: WORKSHOP 13 5/F BLOCK B VERISTRONG INDUSTRIAL CENTRE, NO.34-36 AU PUI WAN STREET SHATIN NT.
  - **Address (ZH)**: 新界沙田坳背灣街34-36號豐盛工業中心B座5樓13室
  - **Contacts**: Tel `(852)2581-1655` | Fax `(852) 2541-7372`
- **Buyer / Consignee**: `HELEN OF TROY MACAO LIMITED`
  - **Address (EN)**: AVENIDA XIAN XING HAI NO.105
CENTRO GOLDEN DRAGON
14 ANDAR H,I,J,K MACAU
  - **Contacts**: Tel `(853)2875- 3288` | Fax `(853)2875- 3328`
- **Manufacturer**: `Dongguan Benchuang Plastics & Metals Co Ltd.`
  - **Address (EN)**: No. 66 13th Road Longyan AVE, Longyan Village Humen Dongguan
Guangdong. Post code 523920
  - **Contacts**: Tel `(86)769-85557561、2` | Fax `(86)769-85551023`
- **Shipment**: POL: `YANTIAN` | POD: `LONG BEACH, US` | ETD/Sailing: `SEP 05, 2026` | COO: `China`

### 明细行（5 行）
| Row | Page | PO# | Line | Item No. | Description | Qty | Unit | Unit Price | Dis% | Amount |
|---:|---:|---|---:|---|---|---:|---|---:|---|---:|
| 1 | 4 | 232001 | 2 | `13206100V1` | OXO GG SUCTION CORNER BASKET | 8634 | PC | 2.719 | — | 23475.85 |
| 2 | 4 | 232001 | 3 | `23134000N4` | OXO SW SUCTION FOGLESS MIRROR | 180 | PC | 3.052 | — | 549.36 |
| 3 | 4 | 232001 | 3 | `23134000N4` | OXO SW SUCTION FOGLESS MIRROR | 8892 | PC | 3.052 | — | 27138.38 |
| 4 | 4 | 232001 | 4 | `23227000N1` | OXO SW SUCTION HOOK | 9072 | PC | 1.397 | — | 12673.58 |
| 5 | 4 | 232001 | 5 | `23166700N3` | OXO SW SUCTION SOAP DISH | 5088 | PC | 1.569 | — | 7983.07 |

- **Totals**: **Amount**: `71820.25`
- **Amount in Words**: `UNITED STATES DOLLARS SEVENTY ONE THOUSAND EIGHT HUNDRED TWENTY AND CENTS TWENTY FIVE ONLY.`

### 银行与汇款信息（测试版全量保留）
- Bank: `BANK OF CHINA (HONG KONG) LTD.` | A/C Name: `BOFORD CREATION LIMITED` | A/C Type: `MULTI C/A S/A` | A/C No.: `012-709-9-205886-9` | SWIFT: `BKCHHKHHXXX`

---

## [d03] packing_list — INV-0227-26-55 (p5–p6)

- **Date**: `SEP 02, 2026`
- **Seller / Shipper**: `BOFORD CREATION LIMITED`（`本創有限公司`）
  - **Address (EN)**: WORKSHOP 13 5/F BLOCK B VERISTRONG INDUSTRIAL CENTRE, NO.34-36 AU PUI WAN STREET SHATIN NT.
  - **Address (ZH)**: 新界沙田坳背灣街34-36號豐盛工業中心B座5樓13室
  - **Contacts**: Tel `(852)2581-1655` | Fax `(852) 2541-7372`
- **Buyer / Consignee**: `OXO INTERNATIONAL LTD`
- **Manufacturer**: `Dongguan Benchuang Plastics & Metals Co Ltd.`
  - **Address (EN)**: No. 66 13th Road Longyan AVE, Longyan Village Humen Dongguan
Guangdong. Post code 523920
  - **Contacts**: Tel `(86)769-85557561、2` | Fax `(86)769-85551023`
- **Shipment**: POL: `YANTIAN` | POD: `LONG BEACH, US` | ETD/Sailing: `SEP 05, 2026`

### 装箱明细（5 项，已区分单箱值与总计值）
| Row | Page | Container / Seal | PO# / Line | Item No. | Ctn Range | Cartons | Qty/Ctn | Total Qty | N.W./Ctn | Total N.W. | G.W./Ctn | Total G.W. | CBM |
|---:|---:|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | 5 | FFAU2505695 / — | 232001 / 2 | `13206100V1` | 1 - 2878 | 2878 | 3 | 8634 | 1.28 | 3683.84 | 1.85 | 5324.30 | 65.36 |
| 2 | 5 | FFAU2505695 / — | 232001 / 3 | `23134000N4` | 1 - 10 | 10 | 18 | 180 | 5.36 | 53.60 | 8.62 | 86.20 | 0.83 |
| 3 | 6 | TXGU7190507 / — | 232001 / 3 | `23134000N4` | 1 - 494 | 494 | 18 | 8892 | 5.36 | 2647.84 | 8.62 | 4258.28 | 41.07 |
| 4 | 6 | TXGU7190507 / — | 232001 / 4 | `23227000N1` | 1 - 252 | 252 | 36 | 9072 | 4.05 | 1020.60 | 6.29 | 1585.08 | 11.96 |
| 5 | 6 | TXGU7190507 / — | 232001 / 5 | `23166700N3` | 1 - 212 | 212 | 24 | 5088 | 3.96 | 839.52 | 6.22 | 1318.64 | 13.06 |

---

## [d04] factory_pack_declaration — — (p7)

- **Seller / Shipper**: `BOFORD CREATION LIMITED`
  - **Address (EN)**: Workshop 13 5/F, Block B Veristrong Industrial Centre, No.34-36 AU PUI WAN Street Shatin New Territories HONGKONG
- **Buyer / Consignee**: `OXO INTERNATIONAL LTD`
  - **Address (EN)**: 201 E. Main St. Suite 300, El Paso, TX 79901
- **Ship To**: `OXO INTERNATIONAL LTD`
  - **Address (EN)**: 201 E. Main St. Suite 300, El Paso, TX 79901
- **Manufacturer**: `Dongguan Benchuang Plastics & Metals Co.,Ltd`
  - **Address (EN)**: No.66 13th Longyan Load Longyan AVE Humen Town Dongguan Guangdong, China
  - **Contacts**: Attn/Name `Yoyo Zhang` | Tel `+86 0769-85557571`

### Container 1: `FFAU2505695` (Seal: `FJ28940219` | Size: `1*40HQ`)
- Return Date: `9/2/2026` | Cartons: `2888` | Qty: `8814` | Gross Wt (kg): `5410.50` | CBM: `66.19`
| Seq | Page | PO# | Line | Item No. | Description | HTS | Cartons | Qty | G.W. (kg) | CBM |
|---:|---:|---|---:|---|---|---|---:|---:|---:|---:|
| 1 | 7 | 232001 | 2 | `13206100V1` | — | `392490` | 2878 | 8634 | 5324.3 | 65.36 |
| 2 | 7 | 232001 | 3 | `23134000N4` | — | `392490` | 10 | 180 | 86.2 | 0.83 |

### Container 2: `TXGU7190507` (Seal: `FJ28938968` | Size: `1*40HQ`)
- Return Date: `9/2/2026` | Cartons: `958` | Qty: `23052` | Gross Wt (kg): `7162` | CBM: `66.09`
| Seq | Page | PO# | Line | Item No. | Description | HTS | Cartons | Qty | G.W. (kg) | CBM |
|---:|---:|---|---:|---|---|---|---:|---:|---:|---:|
| 3 | 7 | 232001 | 3 | `23134000N4` | — | `392490` | 494 | 8892 | 4258.28 | 41.07 |
| 4 | 7 | 232001 | 4 | `23227000N1` | — | `392490` | 252 | 9072 | 1585.08 | 11.96 |
| 5 | 7 | 232001 | 5 | `23166700N3` | — | `392490` | 212 | 5088 | 1318.64 | 13.06 |

- **Totals**: **Cartons**: `3846` | **Qty**: `31866` | **CBM**: `132.28`

---

## [d05] ht_invoice — 93026 (p9)

- **Date**: `2026-09-09` | **Currency**: `USD` | **Freight**: `Paid`
- **Seller / Shipper**: `HELEN OF TROY MACAO LIMITED`
  - **Address (EN)**: Avenida Xian Xing Hai No. 105, Centro Golden Dragon, 14 andar H. I. J. K. Macau
- **Ship To**: `OXO INTERNATIONAL INTERNAL`
  - **Address (EN)**: OXO ARLINGTON (HMO TO OXT), 225 HICKORY WITHE RD, ARLINGTON, TN 30082, United States
- **Shipment**: Vessel: `FV634N MSC NELA`

### 明细行（6 行）
| Row | Page | P.O. No. | Qty | Ctn | Item No. | Description | Origin | Tariff Code | Unit Price | Amount |
|---:|---:|---|---:|---:|---|---|---|---|---:|---:|
| 1 | 9 | 324904 | 2445 | 815 | `13206100V1` | OXO GG SUCTION CORNER BASKET | China | `3924.90.5650` | 3.69784 | 9041.22 |
| 2 | 9 | 324904 | 6189 | 2063 | `13206100V1` | OXO GG SUCTION CORNER BASKET | China | `3924.90.5650` | 3.69784 | 22885.93 |
| 3 | 9 | 324904 | 180 | 10 | `23134000N4` | OXO SW SUCTION FOGLESS MIRROR | China | `3924.90.5650` | 4.15072 | 747.13 |
| 4 | 9 | 324905 | 9072 | 252 | `23227000N1` | OXO SW SUCTION HOOK | China | `3924.90.5650` | 1.89992 | 17236.07 |
| 5 | 9 | 324905 | 8892 | 494 | `23134000N4` | OXO SW SUCTION FOGLESS MIRROR | China | `3924.90.5650` | 4.15072 | 36908.20 |
| 6 | 9 | 324905 | 5088 | 212 | `23166700N3` | OXO SW SUCTION SOAP DISH | China | `3924.90.5650` | 2.13384 | 10856.98 |

- **Totals**: **Amount**: `97675.53` | **Currency**: `USD`

---

## QA & Validation Summary
- **Overall Status**: `warning` (pass=11, pass_with_tolerance=3, warning=1, fail=0, notes/warnings=24)

| Check ID | Rule | Doc | Status | Expected | Actual | Delta | Note |
|---|---|---|---|---|---|---|---|
| `chk-d01-r09-row-ids` | `R09` | `d01` | `pass` | 5 | 5 | 0 no item_no | — |
| `chk-d02-r01-lines` | `R01` | `d02` | `pass_with_tolerance` | 5 rows | 5/5 ok (4 within rounding tol) | 0 | — |
| `chk-d02-r02-total` | `R02` | `d02` | `pass_with_tolerance` | 71820.25 | 71820.24 | -0.01 | Line rounding delta -0.01 within tolerance; unrounded sum 71820.246 rounds exactly to printed total 71820.25. |
| `chk-d02-r09-row-ids` | `R09` | `d02` | `pass` | 5 | 5 | 0 no item_no | — |
| `chk-d03-r04-packing` | `R04` | `d03` | `pass` | 15 checks | 15/15 ok | 0 | — |
| `chk-d03-r09-row-ids` | `R09` | `d03` | `pass` | 5 | 5 | 0 no item_no | — |
| `chk-d04-r09-row-ids` | `R09` | `d04` | `pass` | 5 | 5 | 0 no item_no | — |
| `chk-d05-r08-lines` | `R08` | `d05` | `pass_with_tolerance` | 6 rows | 6/6 ok (6 within rounding tol) | 0 | — |
| `chk-d05-r08-total` | `R08` | `d05` | `pass` | 97675.53 | 97675.53 | 0.00 | Sum of printed line amounts equals printed total exactly. |
| `chk-d05-r09-row-ids` | `R09` | `d05` | `pass` | 6 | 6 | 0 no item_no | — |
| `chk-pkg-r05-cross-qty` | `R05` | `package` | `pass` | supplier_invoice=31866 | supplier_invoice=31866, packing_list=31866, fpd=31866 | 0 | — |
| `chk-pkg-r05-cross-cartons` | `R05` | `package` | `pass` | 3846 | 3846 | 0 | — |
| `chk-pkg-r06-gross-weight` | `R06` | `package` | `warning` | 7162.000 | 12572.50 | 5410.500 | — |
| `chk-pkg-r07-ht-vs-supplier-qty` | `R07` | `package` | `pass` | total=31866 (4 SKUs) | total=31866 (4 SKUs) | 0 | Per-SKU qty exact match across both invoice tiers (amounts intentionally not compared). |
| `chk-pkg-r13-page-coverage` | `R13` | `package` | `pass` | 1..9 | 9/9 covered (skipped=[8]) | 0 | — |

### Warnings & Notes
- `[CHUNK_WARNING]` (c02): Page 4: The five printed line amounts sum to 71820.24 USD, while the printed invoice total is 71820.25 USD. All amounts are retained as printed.
- `[EXTRACTION_NOTE]` (d01): Sea waybill and both rider pages merged into one document.
- `[EXTRACTION_NOTE]` (d01): Document explicitly marked DRAFT on page 1.
- `[EXTRACTION_NOTE]` (d01): Second container FFAU2505695 begins on page 2 and continues on page 3; seal number FJ28940219 and SKU marks were associated with the same container.
- `[EXTRACTION_NOTE]` (d01): Container FFAU2505695 lists two product descriptions under one combined shipment entry of 2888 cartons, 5410.500 kgs and 66.190 cu. m. Individual product carton counts, weights and measurements are not separately printed.
- `[EXTRACTION_NOTE]` (d01): Total Items 3846 represents the aggregate carton count: 494 + 252 + 212 + 2888 = 3846.
- `[EXTRACTION_NOTE]` (d01): The three separately printed gross weights for container TXGU7190507 sum to 7162.000 kgs. This is a calculated value, not a separately printed container total.
- `[EXTRACTION_NOTE]` (d01): Product quantities of 8892, 9072 and 5088 PCS are calculated from printed carton counts and per-carton quantities; they are not explicitly printed as totals.
- `[EXTRACTION_NOTE]` (d01): The two product descriptions under container FFAU2505695 are preserved as distinct line items without assigning unsupported individual carton quantities.
- `[EXTRACTION_NOTE]` (d01): Place of receipt and shipment dates contain placeholder X characters and were recorded as null.
- `[EXTRACTION_NOTE]` (d01): The document states 2 Two rider pages, both included in this extraction.
- `[DATE_NOT_ISO]` (d02): Date not ISO YYYY-MM-DD: 'SEP 02, 2026'
- `[DATE_NOT_ISO]` (d03): Date not ISO YYYY-MM-DD: 'SEP 02, 2026'
- `[EXTRACTION_NOTE]` (d04): The field labeled 'Total # of Cntrs in this shipment' contains the exact printed value '3846 CTNS'. This represents cartons rather than a container count. The printed value has been preserved without correction.
- `[EXTRACTION_NOTE]` (d04): Container blocks 3, 4, and 5 are unfilled templates and have been excluded from the containers array.
- `[EXTRACTION_NOTE]` (d04): The five product rows are preserved individually, including PO 232001 line 3, which appears in both containers.
- `[EXTRACTION_NOTE]` (d04): The document does not explicitly print a combined shipment total for cartons, pieces, CBM, or KGS. The totals object contains calculated sums of the two populated container totals.
- `[EXTRACTION_NOTE]` (d04): The shipper selection radio buttons appear unfilled; neither Seller nor Manufacturer is confirmed.
- `[EXTRACTION_NOTE]` (d04): The stuffing location Yes and No radio buttons appear unfilled; the selection cannot be determined.
- `[EXTRACTION_NOTE]` (d05): The invoice does not specify a quantity unit; qty_unit is null for all line items.
- `[EXTRACTION_NOTE]` (d05): The P.O. NO. column contains 'SO' and the corresponding purchase order numbers 324904 and 324905 on separate lines. Both values are preserved in their respective fields.
- `[EXTRACTION_NOTE]` (d05): The CUSTOMER P.O. NO. column is blank throughout the document.
- `[EXTRACTION_NOTE]` (d05): The printed total of USD 97675.53 is preserved without adjustment.
- `[MISSING_CROSS_DOC_METRIC]` (package): Incomplete transport.measurement_cbm across 1 doc(s); skipped cross-doc comparison.
