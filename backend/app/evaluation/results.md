# Evaluation results

Run on 2026-12-28. Embedding model `sentence-transformers/all-MiniLM-L6-v2`, chunks 700/100, top-k 5, hybrid search, similarity threshold 0.3.

## Retrieval

| Metric | Result |
|---|---|
| Answerable questions | 24 |
| Hit rate@5 | 100.0% |
| Precision@5 | 42.5% |
| Recall@5 | 88.3% |
| Mean reciprocal rank | 0.844 |

## Answers

Model `gemini-3.5-flash-lite`.

| Metric | Result |
|---|---|
| Questions | 30 |
| Passed | 29 |
| Answer correctness | 100.0% |
| Completeness | 100.0% |
| Citation accuracy | 96.2% |
| Citation precision | 100.0% |
| False abstention rate | 0.0% |
| Unanswerable abstained | 100.0% |
| Hallucination rate | 0.0% |

## Answers for manual review

### Q01: pass

**Question:** What is the minimum amount needed to open a fixed deposit?

**Expected:** ₹1,000

**Actual:** FinBase offers digital Fixed Deposits starting with a minimum deposit of ₹1,000 per booking.

**Cited:** sample_1.pdf p1

### Q02: pass

**Question:** What is the personal loan processing fee?

**Expected:** 1.5% of the sanctioned loan amount (minimum ₹1,000, maximum ₹15,000), plus 18% GST

**Actual:** The standard processing fee is 1.5% of the gross sanctioned loan amount, subject to a minimum of ₹1,000 and a maximum of ₹15,000. Goods and Services Tax (GST) at 18% is applicable over and above the processing fee and is deducted upfront from the disbursed proceeds.

**Cited:** sample_5.pdf p2

### Q03: pass

**Question:** What is the foreclosure charge if I close my personal loan before 24 months?

**Expected:** 3% of the outstanding principal (the fee schedule adds 18% GST)

**Actual:** The applicable foreclosure charge if the loan is closed prior to completing 24 months is 3% of the outstanding principal balance plus 18% GST.

**Cited:** sample_5.pdf p9, sample_5.pdf p3, sample_5.pdf p9

### Q04: pass

**Question:** Can I close my personal loan within 3 months of taking it?

**Expected:** No. Full foreclosure is not permitted in the first 6 months after disbursal

**Actual:** No. Full foreclosure is strictly not permitted within the initial 6 months from the date of loan disbursal.

**Cited:** sample_5.pdf p10, sample_5.pdf p3

### Q05: pass

**Question:** How much of my personal loan can I prepay without paying a penalty?

**Expected:** Up to 25% of the outstanding principal once per financial year, after at least 6 EMIs

**Actual:** You can part-prepay up to 25% of the current outstanding principal balance once per financial year without attracting any penalty, provided you have completed a minimum of 6 consecutive monthly EMI cycles from the disbursal date.

**Cited:** sample_5.pdf p10, sample_5.pdf p3

### Q06: pass

**Question:** What is the difference between the regular and senior citizen fixed deposit rates for a deposit of 1 to 2 years?

**Expected:** Regular customers get 7.50% p.a. and senior citizens 8.00% p.a., a difference of 0.50%

**Actual:** Senior citizen depositors aged 60 years and above are entitled to an additional interest rate of 0.50% p.a. across all deposit tenures, which for a 1 year to less than 2 years deposit means an increase from the regular customer rate of 7.50% p.a. to a senior citizen rate of 8.00% p.a.

**Cited:** sample_1.pdf p2, sample_1.pdf p1, sample_1.pdf p8

### Q07: pass

**Question:** How do the foreign currency markup fees differ between the Neo, Luxe and Metal credit cards?

**Expected:** Neo 3.50%, Luxe 1.50%, Metal 1.00%

**Actual:** - FinBase Neo: 3.50% on all cross-border and foreign currency transactions (noted as 3.50% + GST in the fee schedule).
- FinBase Luxe: 1.50% on all international transactions (noted as 1.50% + GST in the fee schedule).
- FinBase Metal: 1.00% markup on international transactions (noted as 1.00% + GST in the fee schedule).

**Cited:** sample_3.pdf p9, sample_3.pdf p10, sample_3.pdf p9, sample_3.pdf p2, sample_3.pdf p1

### Q08: pass

**Question:** What is the credit card late payment fee if my balance is ₹8,000?

**Expected:** ₹750 plus GST (balances from ₹5,001 to ₹10,000)

**Actual:** For a balance between ₹5,001 and ₹10,000, the late payment fee is ₹750 + GST for FinBase Neo, FinBase Luxe, and FinBase Metal cards.

**Cited:** sample_3.pdf p9

### Q09: pass

**Question:** What interest is charged on an unpaid credit card balance?

**Expected:** 3.49% per month (41.88% per annum)

**Actual:** Unpaid statement balances attract interest at 3.49% per month (effective 41.88% per annum), calculated from transaction date until full realization.

**Cited:** sample_3.pdf p2

### Q10: pass

**Question:** What do I need to have ready for Video KYC?

**Expected:** Original physical PAN card, a blank white sheet of paper and a black or blue pen, internet with camera and microphone, and GPS enabled in India

**Actual:** To complete Video KYC, you need to have the following ready:- Original physical PAN card in hand (laminated original card; screenshots or photocopies are strictly rejected).- A blank white sheet of paper and a black or blue pen for live on-camera signature capture.- High-speed internet connection and active smartphone/laptop camera and microphone.- Device geolocation (GPS) must be enabled to verify physical presence within India during the video session.

**Cited:** sample_6.pdf p2

### Q11: pass

**Question:** What are the eligibility requirements for a salaried person applying for a personal loan?

**Expected:** Indian citizen aged 21 to 58; net salary of at least ₹25,000 by bank transfer; 6 months with the current employer and 12 months total experience; bureau score of 720 or more; no overdue payments in 12 months; FOIR up to 55%

**Actual:** Salaried applicants for a personal loan must meet the following eligibility requirements:
- Minimum net monthly in-hand salary of ₹25,000 credited directly via bank transfer (IMPS/NEFT/RTGS); cash or bearer cheque salary disbursements are strictly inadmissible.
- Minimum continuous employment of 6 months with the current employer, and minimum 12 months total verifiable work experience.
- Indian citizenship and residency within Indian territorial boundaries at the time of application.
- Minimum age of 21 years completed at the date of loan application submission.
- Maximum age of 58 years at loan application (or 60 years at the scheduled loan maturity date, whichever is earlier).
- A bureau score (TransUnion CIBIL or Experian) of not less than 720.
- Zero Days Past Due (DPD) occurrences across all active credit facilities over the trailing 12 months.
- No write-offs, settlements, or restructured loan flags on record within the last 36 months.
- Total existing Fixed Obligation to Income Ratio (FOIR) must not exceed 55% including the proposed FinBase EMI.

**Cited:** sample_5.pdf p2, sample_5.pdf p2, sample_5.pdf p2

### Q12: fail

**Question:** Do I need a PAN card for a personal loan, and what is the minimum monthly salary to qualify?

**Expected:** Yes, PAN is mandatory for personal loans, and the minimum net monthly salary is ₹25,000

**Actual:** Salaried individuals must have a minimum net monthly in-hand salary of ₹25,000 credited directly via bank transfer (IMPS/NEFT/RTGS). Cash or bearer cheque salary disbursements are strictly inadmissible. The provided context does not cover whether a PAN card is required for a personal loan.

**Cited:** sample_5.pdf p10, sample_5.pdf p2

### Q13: pass

**Question:** Is there a charge for IMPS transfers, and how quickly is a failed IMPS reversal completed?

**Expected:** IMPS transfers are free, and FinBase reverses a failed IMPS transaction within T+1 business day

**Actual:** IMPS transfers are free for all active account holders, up to ₹5,00,000 per calendar day, and all digital IMPS outward transfers are 100% free with zero transaction fees. Regarding a failed IMPS reversal, the regulatory SLA is T + 1 Day and FinBase Standard SLA is T + 1 Business Day. If delayed, customer compensation is ₹100 per day beyond T+1.

**Cited:** sample_4.pdf p9, sample_2.pdf p8, sample_4.pdf p2

### Q14: pass

**Question:** How long before money from a failed UPI payment comes back to me?

**Expected:** Within T+2 business days

**Actual:** Failed UPI debits are automatically credited back to your account within T+2 business days (where T is the transaction date) under RBI and NPCI guidelines.

**Cited:** sample_2.pdf p9, sample_2.pdf p2

### Q15: pass

**Question:** I think someone is using my cards without permission. How do I block them right away and who do I call?

**Expected:** Freeze all cards in the app under Security, and call the 24/7 fraud helpline 1800-346-2273 (1800-FIN-BASE)

**Actual:** You can block your cards and report fraud immediately using the following methods:
- Instant In-App Freeze: Open FinBase App -> Security -> Toggle 'Freeze All Cards' to immediately disable POS, online, and ATM transactions.
- 24/7 Dedicated Fraud Helpline: Call toll-free 1800-FIN-BASE (1800-346-2273) or email fraud-alert@finbase.com.

**Cited:** sample_6.pdf p2, sample_6.pdf p9

### Q16: pass

**Question:** I have not used my account in three years. What has happened to it and how do I get it working again?

**Expected:** After 24 months without transactions it is dormant. Reactivate it in the app with a digital re-KYC self-declaration and video verification

**Actual:** If no customer transactions occur for 24 continuous months, the account automatically transitions to Dormant status. Since you have not used your account in three years, it is classified as Dormant. To get it working again, please note that reactivation cannot be performed over phone support. You must complete a 1-minute digital re-KYC self-declaration and video verification via the FinBase App.

**Cited:** sample_6.pdf p2

### Q17: pass

**Question:** What is the daily UPI limit, and what is it in the first 24 hours after I reset my PIN?

**Expected:** ₹1,00,000 a day (up to 20 transactions), and ₹5,000 in the first 24 hours after a PIN reset

**Actual:** - Standard Daily UPI Limit: Up to ₹1,00,000 per calendar day across peer-to-peer (P2P) transfers, or a maximum of 20 outbound UPI payments per rolling 24-hour window.
- First 24-Hour Cooling Period Security Restriction after resetting a UPI PIN: Outward UPI payments are restricted to a maximum cumulative limit of ₹5,000 for the initial 24 hours following the PIN reset.

**Cited:** sample_2.pdf p1, sample_2.pdf p9

### Q18: pass

**Question:** What are the Video KYC operating hours?

**Expected:** Monday to Saturday, 9:00 AM to 8:00 PM IST, closed on national holidays

**Actual:** Video KYC agents are available Monday through Saturday from 9:00 AM to 8:00 PM IST (excluding national holidays / closed on national holidays).

**Cited:** sample_6.pdf p8, sample_6.pdf p2

### Q19: pass

**Question:** What is my liability if I report a fraudulent transaction 5 days after getting the alert?

**Expected:** Capped at ₹5,000 or the transaction value, whichever is lower

**Actual:** If reported between 4 to 7 calendar days, customer liability is capped at ₹5,000 (or transaction value, whichever is lower).

**Cited:** sample_6.pdf p2

### Q20: pass

**Question:** What savings interest rates apply to a balance of ₹5,00,000?

**Expected:** 3.50% p.a. on the first ₹1,00,000 and 6.00% p.a. on the remaining ₹4,00,000

**Actual:** For an account balance of ₹5,00,000, the interest rates are applied as follows:
- The first ₹1,00,000 earns 3.50% p.a.
- The incremental ₹4,00,000 earns 6.00% p.a.

**Cited:** sample_4.pdf p9, sample_4.pdf p1

### Q21: pass

**Question:** What does a physical debit card cost?

**Expected:** ₹199 plus GST to issue, and an annual fee of ₹199 plus GST

**Actual:** A physical debit card has a one-time issuance fee of ₹199 + GST and a physical debit card annual fee of ₹199 + GST billed on the card anniversary.

**Cited:** sample_4.pdf p10, sample_4.pdf p8

### Q22: pass

**Question:** If an online merchant debit fails, how soon is it reversed and from when is delay compensation paid?

**Expected:** Reversed within T+2 business days. The policy text pays ₹100 a day beyond T+2, but the schedule says beyond T+5 for merchant payments

**Actual:** For P2M Merchant Online Debit Failed transactions, FinBase's standard SLA is T + 2 business days (where T is the transaction date), and customer compensation of ₹100 per day is paid for delays beyond T + 5 days.

**Cited:** sample_2.pdf p8

### Q23: pass

**Question:** Over which year is spending counted for the FinBase Luxe annual fee waiver?

**Expected:** The card tier section says the preceding membership year and the FAQ says the previous calendar year (spend above ₹1,20,000)

**Actual:** The annual fee for subsequent years is 100% waived if the total annual card spend exceeds ₹1,20,000 in the preceding membership year. Note: The FAQ directory also states it is waived if your total annual spends exceed ₹1,20,000 in the previous calendar year.

**Cited:** sample_3.pdf p10, sample_3.pdf p2

### Q24: pass

**Question:** Can I trade Bitcoin on FinBase?

**Expected:** No. FinBase does not offer cryptocurrency trading or wallets

**Actual:** No. FinBase explicitly does NOT offer cryptocurrency trading, Bitcoin or Ethereum wallets, or virtual digital asset exchange services.

**Cited:** sample_1.pdf p9, sample_1.pdf p8

### Q25: pass

**Question:** And what about after that? (follow-up to: What is the foreclosure charge for a personal loan closed before 24 months?)

**Expected:** 1.5% of the outstanding principal

**Actual:** If the loan is foreclosed after completing 24 months, the foreclosure charge is reduced to 1.5% of the outstanding principal plus 18% GST.

**Cited:** sample_5.pdf p3, sample_5.pdf p9

### Q26: pass

**Question:** How can I get it waived? (follow-up to: What is the annual fee for the FinBase Metal credit card?)

**Expected:** By spending more than ₹5,00,000 in a year

**Actual:** The annual fee for the FinBase Metal credit card is waived upon crossing ₹5,00,000 in annual retail spending.

**Cited:** sample_3.pdf p2

### Q27: pass

**Question:** Does FinBase offer a 30-year home loan?

**Expected:** Not available in the knowledge base

**Actual:** I couldn't find information about that in the FinBase knowledge base. Please contact FinBase customer support for clarification.

**Cited:** none

### Q28: pass

**Question:** What is the interest rate on a FinBase car loan?

**Expected:** Not available in the knowledge base

**Actual:** I couldn't find information about that in the FinBase knowledge base. Please contact FinBase customer support for clarification.

**Cited:** none

### Q29: pass

**Question:** What interest rate would I pay on a loan against my fixed deposit?

**Expected:** Not available in the knowledge base

**Actual:** I couldn't find information about that in the FinBase knowledge base. Please contact FinBase customer support for clarification.

**Cited:** none

### Q30: pass

**Question:** What is the fee for sending an international SWIFT transfer from my savings account?

**Expected:** Not available in the knowledge base

**Actual:** I couldn't find information about that in the FinBase knowledge base. Please contact FinBase customer support for clarification.

**Cited:** none

