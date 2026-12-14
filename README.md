# ToxiGuard-RF — Pharma Company Comparison

ToxiGuard-RF opens with company revenue comparison. Search 18 supported pharmaceutical
issuers by Korean/English name, ticker, or CIK; select up to six; compare annual
reported revenue and year-over-year growth; inspect fiscal periods and sources;
download a CSV. English and Korean are supported. The existing ToxiGuard product
revenue scenario workspace remains available through the sidebar.

## Run

```bash
python3 -m pip install -r requirements.txt
python3 -m streamlit run streamlit_app.py
```

The Streamlit Cloud entrypoint remains `streamlit_app.py` in the repository root.
Deploy all files together, including `nora_data.py`, `nora_ui.py`, `data/`, and
`.streamlit/config.toml`. Uploading only `app.py` is insufficient.

## Developer & feedback

Every workspace includes a bilingual developer and feedback section at the end
of the sidebar, matching ToxiGuard CTI. It lists Youngnam Lee · ToxiGuard and
the public contact email, and links to the dedicated ToxiGuard RF feedback form.
**Email the developer** opens an in-app window with a copyable address,
Gmail compose link and default email-app option. The email subject identifies
ToxiGuard RF. The app does not send email or include model inputs in the links.
Deploy `sidebar_contact.py` together with `app.py`.

## What the initial screen contains

The bundled dataset contains **2023–2025** annual consolidated revenue for
**Eli Lilly, Pfizer, Merck & Co. (US/MSD), and Johnson & Johnson**.
The app shows when each official report snapshot was verified. See
[source tables and provenance](data/SOURCES.md). Original reported precision is
preserved: whole USD millions are converted to USD units without implying
greater accuracy. Source pages, report identifiers, fiscal dates and notes are
included with the rows.

The wider registry supports SEC refresh for 18 issuers. Annual revenue coverage
depends on the issuer's available consolidated tags. Korean issuer lookup is
available in **Live company filings → OpenDART**.

## Compare products, markets and company fundamentals

The detailed tabs use SEC annual filings for MRK, LLY and PFE.

- **Revenue comparison and Major products** compare reported sales, YoY growth and CAGR across comparable periods. Product rows add their contribution to year-over-year company growth in the same geography, calculated as the product sales change divided by prior-year company revenue. Global rows also show each product line's share of consolidated revenue.
- **Countries & regions** compares disclosed locations and market groups. U.S. and ex-U.S. totals are available for all three issuers. Separate China and Japan amounts are available for MRK and LLY. Keep each issuer's geographic attribution and regional boundaries in view.
- **Indications** links selected marketed product lines to disclosed uses and shows full product revenue and growth. Product revenues cannot be allocated to individual uses from these tables.
- **Pipeline** compares selected candidates and marketed peers by indication, with filing dates and sources. Select one candidate per company and enter probability of success, launch year and mature annual sales to include its expected revenue in the valuation.
- **Valuation** compares 3–5 years of sales, FCFF and enterprise value using base, upside and downside scenarios. Sales growth, FCFF margin, WACC and terminal growth are editable. Scenario values are measured at fiscal year-end, and the sensitivity grid varies both WACC and terminal growth.
- **Risk** models exclusivity loss, price pressure, pipeline delay and additional debt payments. It includes reported cash-flow and debt measures and, for the FY2025 anchor, company-specific 2026–2030 maturity references. Results flag FCFF shortfalls relative to modeled debt due, annual FCFF declines of more than 20%, and enterprise-value declines of at least 15% against the base. These thresholds are classroom assumptions.

The original filing links and calculation scope appear in the app. The SEC
refresh button updates company revenue only. Other tabs use the bundled,
source-linked snapshots.

## Drug search

Select **Drug search** in the sidebar and enter an active ingredient or brand
name. Examples include tirzepatide, Keytruda, semaglutide, and acetaminophen.
Selected medicines also have Korean aliases such as 티르제파타이드, 키트루다, 오젬픽,
and 타이레놀. The catalog uses bundled FDA snapshots and SEC filing and label
references. [Catalog sources and coverage](data/DRUG_CATALOG_SOURCES.md)

Results linked to the SEC snapshot show the annual revenue and growth of the
original reported line. Distinct brands can map to the same product family.
The **Major products** tab can filter the currently selected companies by the
same ingredient and brand names.

From matching drug results, **Compare companies linked to these results**
opens the company comparison with the selected year and product filter.

## SEC refresh

`SEC_USER_AGENT` may be configured as an environment variable or a Streamlit
secret with the operator's real organization and contact email:

```toml
SEC_USER_AGENT = "Organization contact@example.org"
```

Replace the example with a real operator contact; do not commit secrets. Without
configuration, the client truthfully identifies NORA and this repository URL.
SEC may deny a deployment's network/IP even when the header is configured.
The app groups refresh failures and retains the original source and date of
previously loaded data. When a request is refused, rate-limited, or blocked
by the proxy, the remaining requests in that refresh are paused. Successful
results are cached for one hour with their original retrieval timestamp.

## Live company filings

Select **Live company filings** in the sidebar or open it from the company
comparison. **SEC EDGAR** retrieves the selected issuer's profile and up to 15
recent filings directly from SEC Submissions. Filing and report dates appear
alongside the filing links. The separate SEC revenue button refreshes annual
company sales.

**OpenDART** can look up Korean listed companies by name or exchange ticker.
An eight-digit DART company code also works directly. It retrieves the company
profile, recent filings and the selected year's consolidated statements.
The statements keep their reported currency. Configure `OPENDART_API_KEY`
as a Streamlit secret or a secure environment binding and allow HTTPS to
`opendart.fss.or.kr` in the app's runtime.
[OpenDART API portal](https://opendart.fss.or.kr/)

## Comparison rules

- Annual duration facts only (330–400 days); quarter/YTD facts are excluded.
- Only an explicit allowlist of standard consolidated revenue concepts is used.
- Actual period start/end determines the observation, not the filing's `fy`
  context. Comparative columns and restatements retain their provenance.
- Takeda's April–March fiscal year is labelled by its starting year. Other
  issuer years use filing metadata or explicitly marked period-derived years.
- Reported currencies are kept separate. The app never ranks across currencies.
- Growth requires adjacent comparable annual periods, positive prior revenue,
  and a consistent currency/concept. Prior-year values from the same filing are
  preferred; incompatible restatements leave growth blank.
- Company revenue may include non-pharmaceutical divisions and collaboration
  income. Fiscal dates and corporate scope must be checked when interpreting
  comparisons. Growth is nominal, not currency/acquisition adjusted.

## Product revenue scenarios

The original scenario calculations are retained. Switching workspaces or
languages preserves input state. Loading a scenario explicitly resets its
evidence, currency and pipeline inputs. Company-total revenue remains blocked
from use as a product/indication market anchor. Live lookup never silently falls
back to unverified built-in reference data; reference lookups require a matching
fiscal year.

## Validation

```bash
python3 -m unittest discover -v
```

Tests cover annual-vs-quarterly facts, comparative years, restatements, foreign
currencies, fiscal labels, Korean aliases, growth gaps, source preservation,
failed refresh, language/workspace state, and the existing forecast model.
Fixtures and mocked UI refresh tests do not imply successful live SEC access.

## Telmisartan case study (local integration)

Open `?case=telmisartan` or select **Telmisartan 사례 연구**. The case compares
three hypothetical Korean development strategies: monotherapy generic,
telmisartan/amlodipine, and telmisartan/amlodipine/indapamide. Source records,
reported Yuhan Twynsta sales, and editable commercial assumptions are separated.
The reference product's clinical/approval status is not the hypothetical
project's development stage or probability of success.

Revenue is a patient-based scenario, not a market inferred from company sales.
All commercial defaults are teaching assumptions. Result money is displayed in
KRW 100 million; raw CSV fields ending `_krw_m` are KRW million. Peak within the
2027–2034 horizon and revenue at target share/base-year patients are distinct.
Net contribution subtracts success-weighted post-launch fixed costs and the
full development budget; it is not profit, NPV or valuation.

`telmisartan_case.py` and `data/telmisartan_case.json` are shared byte-for-byte
with VCC. The JSON handoff preserves edited assumptions; VCC validates scope
and recalculates numbers. Its link opens case defaults, not the edited values.
Set `VCC_APP_URL` to the paired local preview when testing. Defaults point to
the existing public app, which needs the matching VCC update before this case
can be opened there. Source snapshot reviewed 2026-09-28–29. No public deployment
was performed as part of creating this case.

The case assumption tab can restore a saved NORA or VCC JSON after validation.
Only the selected strategy is replaced; other case assumptions and existing
company/forecast inputs remain unchanged. Product revenue context now includes
Yuhan Twynsta domestic sales and CKD Telminuvo reported product sales for
2023–2025. CKD does not split domestic/export sales in this product row; keep
that scope difference visible and do not infer comparable market shares.
