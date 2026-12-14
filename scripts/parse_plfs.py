#!/usr/bin/env python3
"""Extract Bihar + all-India rows from PLFS 2025 Annual Report Appendix-A state tables.
State-level only (PLFS is not district-representative) -> status STATE_OR_REGION_ONLY for district use.
Output: data/raw_extracted/plfs_2025_bihar.json
"""
import json, re, pathlib
import pdfplumber

ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = ("https://www.mospi.gov.in/uploads/publications_reports/publications_reports1780040415321_0624fb13-fb47-40bc-b470-"
       "7c7e9635c3ef_PLFS_2025_F_REV_29052026.pdf")
# page -> (key, column labels)
RUP9 = ["rural_male", "rural_female", "rural_person", "urban_male", "urban_female", "urban_person", "total_male", "total_female", "total_person"]
EDU = ["not_literate", "literate_upto_primary", "middle", "secondary", "higher_secondary", "diploma_certificate", "graduate", "postgraduate_above", "secondary_and_above", "all", "sample_persons"]
STATUS = ["own_account_employer", "helper_household_enterprise", "all_self_employed", "regular_wage_salaried", "casual_labour", "all"]
PAGES = {
    84: ("dependency_ratio_per100_15_64", ["rural", "urban", "total"]),
    87: ("literacy_rate_total", ["male_7plus", "male_5plus", "female_7plus", "female_5plus", "person_7plus", "person_5plus"]),
    96: ("education_attainment_15plus_persons", EDU),
    94: ("education_attainment_15plus_male", EDU),
    95: ("education_attainment_15plus_female", EDU),
    116: ("avg_years_formal_education_15plus", RUP9),
    142: ("LFPR_ps_ss_15_29", RUP9), 143: ("LFPR_ps_ss_15_59", RUP9), 144: ("LFPR_ps_ss_15plus", RUP9), 145: ("LFPR_ps_ss_all_ages", RUP9),
    147: ("WPR_ps_ss_15_29", RUP9), 148: ("WPR_ps_ss_15_59", RUP9), 149: ("WPR_ps_ss_15plus", RUP9), 150: ("WPR_ps_ss_all_ages", RUP9),
    152: ("UR_ps_ss_15_29", RUP9), 153: ("UR_ps_ss_15_59", RUP9), 154: ("UR_ps_ss_15plus", RUP9), 155: ("UR_ps_ss_all_ages", RUP9),
    159: ("employment_status_rural_persons", STATUS), 162: ("employment_status_urban_persons", STATUS), 165: ("employment_status_total_persons", STATUS),
    280: ("UR_cws_all_ages", RUP9),
    314: ("avg_monthly_regular_wage_cws_INR", RUP9), 315: ("avg_daily_casual_wage_cws_INR", RUP9), 316: ("avg_30day_self_employed_earnings_cws_INR", RUP9),
}


def nums(s):
    return [float(x.replace(",", "")) if x not in ("-", "*") else None for x in re.findall(r"-?[\d,]+\.?\d*|(?<=\s)-(?=\s|$)|\*", s)]


def main():
    pdf = pdfplumber.open(ROOT / "sources/plfs_2025_annual.pdf")
    out = {"_meta": {"survey": "PLFS Annual Report 2025 (Jan-Dec 2025)", "source_org": "MoSPI / NSO", "url": URL,
                     "granularity": "state", "note": "PLFS is designed for State/UT and all-India estimates; no district estimates exist."}}
    for page, (key, cols) in PAGES.items():
        lines = (pdf.pages[page - 1].extract_text() or "").split("\n")
        title = " ".join(lines[1:4])
        rec = {"page": page, "title": title}
        for l in lines:
            for lab, pref in (("bihar", "Bihar "), ("all_india", "all-India ")):
                if l.startswith(pref) or (lab == "all_india" and l.lower().startswith("all-india ")):
                    v = nums(l[len(pref):])
                    rec[lab] = dict(zip(cols, v)) if cols and len(v) >= len(cols) - 1 else {"raw": l, "values": v}
        if "bihar" not in rec:
            rec["warning"] = "Bihar row not found"
        out[key] = rec
        print(page, key, rec.get("bihar"))
    (ROOT / "data/raw_extracted/plfs_2025_bihar.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
