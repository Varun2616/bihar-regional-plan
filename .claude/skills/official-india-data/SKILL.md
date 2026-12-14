---
name: official-india-data
description: Acquire and parse Indian socio-economic statistics strictly from primary official sources (MoSPI, RBI, NITI, NFHS/IIPS, PRS, state portals). Use whenever pulling a number about Bihar or India.
---
# Official India Data

## Whitelist (primary sources only)
`*.gov.in`, `*.nic.in`, `rbi.org.in`, `nfhsiips.in`/`rchiips.org`, `mospi.gov.in`, `niti.gov.in`, `iwai.gov.in`, `aai.aero`, `bsdma.org`, `fmis.bih.nic.in`, `udiseplus.gov.in`, `aishe.gov.in`, `ncrb.gov.in`, `eshram.gov.in`, `censusindia.gov.in`, `sansad.in`, `pib.gov.in`, `prsindia.org` (verified budget/legislative extracts only), World Bank / UN agencies.
Banned: Reddit, Quora, blogs, social media, news aggregators, Wikipedia, unverified dashboards. A news article may be used only to *locate* an official document, never as the citation.

## Rules
1. Download the document; validate magic bytes (`%PDF`) or JSON shape; discard HTML error pages.
2. Parse tables with `pdfplumber`/`pandas` scripts in `/scripts`, never by manual transcription. Keep page numbers.
3. Price basis: tag every money value `current` or `constant_2011_12`. Never mix.
4. Units: store raw value + unit (`INR_crore`, `INR_lakh`, `INR`, `percent`, `per_1000_live_births`, ...). 1 crore = 100 lakh = 10^7.
5. Record the survey reference year (e.g. NFHS-5 = 2019-21), not the publication year.
6. Normalise district names to the canonical 38-name list in `/data/district_names.json`.
7. If a document cannot be fetched (CAPTCHA, 403, dead link), log it in `/data/raw_extracted/fetch_log.json`; fall back to PIB / sansad.in / MoSPI mirrors; never invent the figure.
