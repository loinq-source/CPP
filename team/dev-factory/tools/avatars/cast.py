"""Who looks like what: one realistic character per member of the team (ids = config/roster.json). Values are MPFB macro sliders (0..1) and CC0 MakeHuman assets."""
def age_value(years):
    """MPFB's age slider: 0.5 is 25 years, 1.0 is 90 years"""
    return .5 + max(0.0, years - 25) / 65 * .5 if years >= 25 else .1875 + (years - 11) / 14 * .3125


CAST = {
    "boss": dict(gender=1.0, age=age_value(47), muscle=.5, weight=.55, height=.55, skin="middleage_caucasian_male", hair="short03", eyebrows="eyebrow007",
                 clothes=["toigo_male_double-breasted_suit", "shoes02"]),
    "lead": dict(gender=1.0, age=age_value(35), muscle=.55, weight=.5, height=.62, skin="young_caucasian_male", hair="short01", eyebrows="eyebrow003",
                 clothes=["toigo_male_suit_tie_and_jacket", "shoes03"]),
    "research-agent": dict(gender=0.0, age=age_value(30), muscle=.4, weight=.42, height=.5, cupsize=.5, skin="young_asian_female", hair="long01", eyebrows="eyebrow004", eyelashes="eyelashes02",
                           clothes=["toigo_female_suit", "toigo_ballet_flats"]),
    "skill-engineer": dict(gender=1.0, age=age_value(26), muscle=.5, weight=.42, height=.5, skin="young_asian_male", hair="short02", eyebrows="eyebrow001",
                           clothes=["male_casualsuit03", "shoes04"]),
    "team-architect": dict(gender=1.0, age=age_value(38), muscle=.5, weight=.55, height=.6, skin="middleage_asian_male", hair="short04", eyebrows="eyebrow005",
                           clothes=["male_elegantsuit01", "shoes01"]),
    "backend-engineer": dict(gender=1.0, age=age_value(32), muscle=.55, weight=.5, height=.55, skin="young_african_male", hair="afro01", eyebrows="eyebrow002",
                             clothes=["male_casualsuit01", "shoes05"]),
    "frontend-engineer": dict(gender=0.0, age=age_value(25), muscle=.35, weight=.4, height=.48, cupsize=.5, skin="young_caucasian_female2", hair="ponytail01", eyebrows="eyebrow006", eyelashes="eyelashes01",
                              clothes=["female_casualsuit02", "shoes06"]),
    "qa-validator": dict(gender=0.0, age=age_value(29), muscle=.4, weight=.45, height=.5, cupsize=.5, skin="young_african_female", hair="bob02", eyebrows="eyebrow008", eyelashes="eyelashes03",
                         clothes=["female_elegantsuit01", "toigo_flats"]),
    "dispatcher": dict(gender=1.0, age=age_value(33), muscle=.5, weight=.5, height=.55, skin="young_caucasian_male2", hair="short01", eyebrows="eyebrow004",
                       clothes=["male_worksuit01", "shoes02"]),
    "release-engineer": dict(gender=1.0, age=age_value(28), muscle=.5, weight=.47, height=.52, skin="young_asian_male", hair="short03", eyebrows="eyebrow009",
                             clothes=["male_casualsuit05", "shoes03"]),
    "mcp-curator": dict(gender=1.0, age=age_value(33), muscle=.45, weight=.5, height=.5, skin="young_caucasian_male", hair="short04", eyebrows="eyebrow010",
                        clothes=["male_casualsuit06", "shoes04"]),
    "staff-creator": dict(gender=0.0, age=age_value(31), muscle=.35, weight=.45, height=.5, cupsize=.5, skin="young_asian_female", hair="bob01", eyebrows="eyebrow011", eyelashes="eyelashes04",
                          clothes=["female_sportsuit01", "toigo_ballet_flats_with_bows"]),
}
