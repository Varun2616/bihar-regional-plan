// Plain-language labels and grouping for the metric keys in the master file.
// Only names and groups live here; every value, unit, year and source comes from the data.
export const THEMES = ['Economy', 'Poverty', 'Education', 'Health', 'Disasters', 'Infrastructure', 'People and land'] as const;
export type Theme = (typeof THEMES)[number];

export interface MetricDef {
  key: string;
  label: string;
  theme: Theme;
  /** replaces the unit text, e.g. "pupils per teacher" */
  unitText?: string;
  /** shown on the map and tables */
  map?: boolean;
  /** show the key in the districts table */
  kind?: 'bool';
}

const d = (key: string, label: string, theme: Theme, extra: Partial<MetricDef> = {}): MetricDef =>
  ({ key, label, theme, map: true, ...extra });

export const METRICS: MetricDef[] = [
  d('per_capita_gddp_current', 'Output per person (GDDP per head)', 'Economy'),
  d('gddp_current', 'Total district output (GDDP)', 'Economy'),
  d('foodgrain_production', 'Foodgrain production', 'Economy'),
  d('maize_production', 'Maize production', 'Economy'),
  d('rice_production', 'Rice production', 'Economy'),
  d('wheat_production', 'Wheat production', 'Economy'),
  d('work_participation_rate_census_2011', 'People who work (share of all people)', 'Economy'),

  d('mpi_headcount', 'People in multidimensional poverty', 'Poverty'),
  d('mpi_intensity', 'How deprived the poor are (intensity)', 'Poverty'),
  d('mpi_score', 'Poverty index score (MPI)', 'Poverty'),
  d('child_marriage_women_20_24', 'Women aged 20 to 24 married before 18', 'Poverty'),

  d('literacy_total', 'Can read and write (age 7+)', 'Education'),
  d('literacy_female', 'Women who can read and write (age 7+)', 'Education'),
  d('literacy_male', 'Men who can read and write (age 7+)', 'Education'),
  d('women_10plus_years_schooling_15_49', 'Women with 10 or more years of schooling', 'Education'),
  d('women_literate_15_49', 'Women aged 15 to 49 who can read', 'Education'),
  d('female_6plus_ever_attended_school', 'Girls and women (6+) who ever attended school', 'Education'),
  d('pupil_teacher_ratio', 'Pupils per teacher', 'Education', { unitText: ' pupils per teacher' }),
  d('schools', 'Number of schools', 'Education', { unitText: ' schools' }),

  d('stunting_u5', 'Children under 5 who are stunted', 'Health'),
  d('wasting_u5', 'Children under 5 who are wasted', 'Health'),
  d('underweight_u5', 'Children under 5 who are underweight', 'Health'),
  d('anaemia_children_6_59m', 'Children (6 to 59 months) with anaemia', 'Health'),
  d('anaemia_women_15_49', 'Women (15 to 49) with anaemia', 'Health'),
  d('institutional_births', 'Births in a health facility', 'Health'),
  d('full_immunisation_12_23m', 'Children (12 to 23 months) fully vaccinated', 'Health'),
  d('health_insurance_hh', 'Households with health insurance', 'Health'),
  d('diarrhoea_prevalence_u5_2wk', 'Children under 5 with diarrhoea in past 2 weeks', 'Health'),
  d('oop_per_delivery_public_facility', 'Out-of-pocket cost of a delivery in a public facility', 'Health'),
  d('imr', 'Infant deaths per 1,000 births', 'Health', { map: false }),
  d('hospital_beds_doctors_per_10k', 'Hospital beds and doctors per 10,000 people', 'Health', { map: false }),

  d('flood_affected_2025_season', 'On the 2025 flood-affected list', 'Disasters', { kind: 'bool' }),
  d('flood_deaths_2025_season', 'Flood deaths, 2025 monsoon', 'Disasters', { map: false }),
  d('disaster_deaths_5yr_avg', 'Deaths from flood, lightning, heat and cold (5-year average)', 'Disasters', { map: false }),

  d('electricity_hh_pop', 'People in homes with electricity', 'Infrastructure'),
  d('clean_cooking_fuel_hh', 'Homes using clean cooking fuel', 'Infrastructure'),
  d('improved_sanitation_hh_pop', 'People using improved sanitation', 'Infrastructure'),
  d('improved_drinking_water_hh_pop', 'People with improved drinking water', 'Infrastructure'),
  d('urban_share', 'People living in towns and cities', 'Infrastructure'),
  d('airport_passengers_fy2025_26', 'Airport passengers', 'Infrastructure', { map: false }),
  d('air_freight_mt_fy2025_26', 'Airport freight', 'Infrastructure', { map: false }),

  d('population_census_2011', 'Population', 'People and land'),
  d('population_density', 'People per square kilometre', 'People and land'),
  d('sex_ratio_census_2011', 'Women per 1,000 men (Census)', 'People and land'),
  d('sex_ratio_total', 'Women per 1,000 men (NFHS)', 'People and land'),
  d('sex_ratio_at_birth', 'Girls born per 1,000 boys', 'People and land'),
  d('child_sex_ratio_0_6', 'Girls per 1,000 boys, age 0 to 6', 'People and land'),
  d('population_below_15', 'People under 15', 'People and land'),
  d('sc_share', 'Scheduled Caste share of population', 'People and land'),
  d('st_share', 'Scheduled Tribe share of population', 'People and land'),
  d('villages', 'Number of villages', 'People and land', { unitText: ' villages' }),
  d('geo_area_sqkm', 'Area', 'People and land'),
  d('forest_area', 'Recorded forest area', 'People and land'),
  d('unemployment_rate', 'Unemployment rate, working age', 'Economy', { map: false }),
  d('education_18_25_attainment', 'Education completed, ages 18 to 25', 'Education', { map: false }),
  d('per_capita_gddp_constant_2011_12', 'Output per person at constant 2011-12 prices', 'Economy', { map: false }),
  d('gddp_constant_2011_12', 'District output at constant 2011-12 prices', 'Economy', { map: false }),
];

export const METRIC_BY_KEY: Record<string, MetricDef> = Object.fromEntries(METRICS.map((m) => [m.key, m]));

export function metricLabel(key: string): string {
  return METRIC_BY_KEY[key]?.label ?? key.replace(/_/g, ' ').replace(/^./, (c) => c.toUpperCase());
}

