# Phase 1 Source & Extract Index

## Fetch log (validated by magic bytes)
| key | status | url |
|---|---|---|
| geojson_bihar | OK (TopoJSON→GeoJSON, 38/38) | https://raw.githubusercontent.com/sssmartsearch/India_Boundary_Updated/master/bihar.json |
| plfs_2025_annual | OK | https://www.mospi.gov.in/uploads/publications_reports/publications_reports1780040415321_0624fb13-fb47-40bc-b47 |
| plfs_2025_press | OK | https://www.mospi.gov.in/uploads/latestReleases/latest_release_1774607827733_3e8964a9-268b-4cc9-ad65-cfc8a9e32 |
| nfhs6_factsheets | OK | https://www.nfhsiips.in/nfhsuser/assets/National%20Family%20Health%20Survey%20(NFHS-6)%202023-2024%20Fact%20Sh |
| nfhs5_bihar_state | OK | https://www.nfhsiips.in/downloadFile.php?link=NFHS-5_StateAndUTFact_Bihar__Bihar.pdf&path=assets%2Fpublication |
| niti_mpi_2023 | OK | https://www.niti.gov.in/sites/default/files/2023-08/India-National-Multidimentional-Poverty-Index-2023.pdf |
| niti_mpi_2024_dp | OK | https://www.niti.gov.in/sites/default/files/2024-01/MPI-22_NITI-Aayog20254.pdf |
| prs_bihar_budget_2026_27 | OK | https://prsindia.org/files/budget/budget_state/bihar/2026/Budget_Analysis_2026-27-Bihar.pdf |
| prs_bihar_budget_2025_26 | OK | https://prsindia.org/files/budget/budget_state/bihar/2025/Bihar_Budget_Analysis_2025-26.pdf |
| des_state_income | OK | https://statedata.bihar.gov.in/dataLab/assets/pdf/latestRelease/stateIncome/stateIncome.pdf |
| des_sdp_bihar | OK | https://statedata.bihar.gov.in/dataLab/assets/pdf/latestRelease/stateIncome/StateDomesticProductOfBihar.pdf |
| rbi_hsis_2025_26 | OK | https://rbidocs.rbi.org.in/rdocs/Publications/PDFs/0HSIS30112026_FL51CD1464EA2843638B1C96BC30BE2889.PDF |
| moca_annual_report_2025 | OK | https://www.civilaviation.gov.in/sites/default/files/2026-04/annual-report-english-2025-moca.pdf |
| ls_au906_airport_capacity | FAILED | https://eparlib.sansad.in/bitstream/123456789/3016492/1/AU906_NB56mn.pdf |
| pib_doc2025915637501 | OK | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2025/sep/doc2025915637501.pdf |
| shipmin_iwt_statistics_2024_25 | OK | https://shipmin.gov.in/sites/default/files/Statistics%20of%20Inland%20Water%20Transport%202024-25.pdf |
| pib_doc2026729936101_waterways | OK | https://static.pib.gov.in/WriteReadData/specificdocs/documents/2026/jul/doc2026729936101.pdf |
| rs_as170_waterways | FAILED | https://eparlib.nic.in/bitstream/123456789/2978531/1/AS170_KTRLOG.pdf |
| iwai_waterways_page | FAILED | https://iwai.nic.in/waterways |
| nfhs5_districts (38 PDFs) | OK | nfhsiips.in publication API — see sources/nfhs5_districts/manifest.json |
| des_district_details (38 districts) | OK | https://statedata.bihar.gov.in/dataLab/ (getDistrictDetails, via page UI) |
| bihar_dmd_flood_2025 (6 daily reports) | OK | betastate.bihar.gov.in Disaster Mgmt Dept flood reports Aug–Oct 2025 |

## Extracted files
| file | size |
|---|---|
| `data/raw_extracted/des_agri_final_2024_25.txt` | 6 KB |
| `data/raw_extracted/des_district_by_code.json` | 29 KB |
| `data/raw_extracted/des_district_details.json` | 41 KB |
| `data/raw_extracted/des_districts_clean.csv` | 9 KB |
| `data/raw_extracted/des_districts_clean.json` | 29 KB |
| `data/raw_extracted/des_hces_2022_23.txt` | 508 KB |
| `data/raw_extracted/des_sdp_bihar.txt` | 0 KB |
| `data/raw_extracted/fetch_log.json` | 7 KB |
| `data/raw_extracted/moca_annual_report_2025.txt` | 663 KB |
| `data/raw_extracted/nfhs5_bihar_state.txt` | 24 KB |
| `data/raw_extracted/nfhs5_districts.csv` | 973 KB |
| `data/raw_extracted/nfhs5_districts.json` | 1411 KB |
| `data/raw_extracted/nfhs6_bihar.txt` | 14 KB |
| `data/raw_extracted/niti_mpi_2023_districts.csv` | 6 KB |
| `data/raw_extracted/niti_mpi_2023_districts.json` | 13 KB |
| `data/raw_extracted/niti_mpi_2024_dp.txt` | 31 KB |
| `data/raw_extracted/phase1_gaps.json` | 2 KB |
| `data/raw_extracted/pib_doc2025915637501.txt` | 6 KB |
| `data/raw_extracted/pib_doc2026729936101_waterways.txt` | 18 KB |
| `data/raw_extracted/plfs_2025_bihar.json` | 11 KB |
| `data/raw_extracted/plfs_2025_press.txt` | 21 KB |
| `data/raw_extracted/prs_bihar_budget_2025_26.txt` | 22 KB |
| `data/raw_extracted/prs_bihar_budget_2026_27.txt` | 31 KB |
| `data/raw_extracted/rbi_hsis_2025_26.txt` | 2494 KB |
| `data/raw_extracted/rbi_hsis_2025_26_bihar.json` | 426 KB |
| `data/raw_extracted/shipmin_iwt_statistics_2024_25.txt` | 484 KB |

## Gap-closing sources added 2026-12-14
| Source | Official URL | Local file | Parsed to |
|---|---|---|---|
| Census 2011 PCA, district (ORGI) | https://censusindia.gov.in/nada/index.php/catalog/42557/download/46183/2011-IndiaStateDist-0000.xlsx | `sources/census2011_pca_district.xlsx` | `census2011_pca_bihar.{json,csv}` (38 + state) |
| NCRB ADSI 2024 (full) | https://www.ncrb.mha.gov.in/uploads/files/1ADSIPublication-2024.pdf | `sources/ncrb_1ADSIPublication-2024.pdf` | `gapfill_2026.json › ncrb_adsi_2024` (Tables 1.2, 1.9) |
| NCRB ADSI 2024 Ch.1 | https://www.ncrb.mha.gov.in/uploads/files/6ADSI-2024Chapter-1AccidentalDeaths.pdf | `sources/ncrb_6ADSI-2024Chapter-1AccidentalDeaths.pdf` | text only |
| PIB (MoES) heat deaths 2018-22 | https://www.pib.gov.in/PressReleasePage.aspx?PRID=2158403&reg=3&lang=2 | `sources/pib_heatwave_2158403.html` | `gapfill_2026.json › pib_heat_deaths_2018_2022` |
| UDISE+ 2024-25 Booklet | https://dashboard.udiseplus.gov.in/report2026/static/media/UDISE+2024_25_Booklet_existing.118ba29d4773e6372f72.pdf | `sources/udise_2024_25_booklet.pdf` | `gapfill_2026.json › udise_2024_25` |
| AAI Traffic News Mar-2026 Annex III/IV/VI | https://aaimgmt.aai.aero.in/files/traffic-news/en_69ea040b5e6bc.pdf (+ en_69ea04a0392f3, en_69ea05323a65a) | `sources/aai_traffic_mar2026_*.pdf` | `gapfill_2026.json › aai_traffic_fy2025_26` |
