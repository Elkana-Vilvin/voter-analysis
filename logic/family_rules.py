from models import reasons
from utils.names import normalize

INVALID_VALUES = {"", "NAN", "NONE"}


def _add_reason(df, idx, reason):
    """Add reason safely (no duplicates)"""
    if reason not in df.at[idx, "suspect_reasons"]:
        df.at[idx, "suspect_reasons"].append(reason)


def apply_family_rules(df):
    """
    FAMILY RULES — PERSON-CENTRIC & SAFE

    RULES IMPLEMENTED:
    0. NAME_MISSING → flag only NAME_MISSING, exclude from family checks
    1. STREET_NAME_UNAVAILABLE
    2. SAME_NAME_IN_SAME_HOUSE
    3. ORPHAN_ONLY_PERSON_IN_HOME
    4. TWO_WIVES_SAME_HUSBAND (exact match)
    5. ADOPTED_NO_RELATIVE (PER PERSON, NOT HOUSE-WIDE)

    IMPORTANT:
    - Adoption is evaluated PER PERSON
    - NAME_MISSING persons are excluded from relation checks
    - Other persons are still evaluated normally
    """

    # --------------------------------------------------
    # NORMALIZE NAME FIELDS
    # --------------------------------------------------
    df["_name_norm"] = df["name"].apply(normalize)
    df["_father_norm"] = df["father_name"].apply(normalize)
    df["_mother_norm"] = df["mother_name"].apply(normalize)
    df["_husband_norm"] = df["husband_name"].apply(normalize)

    # --------------------------------------------------
    # STEP 0: NAME_MISSING (PERSON LEVEL)
    # --------------------------------------------------
    name_missing_indices = set()

    for idx, name in df["_name_norm"].items():
        if name in INVALID_VALUES:
            _add_reason(df, idx, reasons.NAME_MISSING)
            name_missing_indices.add(idx)

    # --------------------------------------------------
    # STEP 1: STREET → HOUSE
    # --------------------------------------------------
    for street, street_grp in df.groupby("street_norm"):

        # STREET missing
        if street in INVALID_VALUES:
            for idx in street_grp.index:
                if idx not in name_missing_indices:
                    _add_reason(df, idx, reasons.STREET_NAME_UNAVAILABLE)
            continue

        for house_no, house_grp in street_grp.groupby("house_no_norm"):

            if house_no in INVALID_VALUES:
                continue

            # ⛔ Exclude NAME_MISSING from family logic
            valid_grp = house_grp[
                ~house_grp.index.isin(name_missing_indices)
            ]

            indices = list(valid_grp.index)
            house_size = len(indices)

            # --------------------------------------------------
            # No valid persons left
            # --------------------------------------------------
            if house_size == 0:
                continue

            # --------------------------------------------------
            # SINGLE PERSON → ORPHAN
            # --------------------------------------------------
            if house_size == 1:
                _add_reason(
                    df,
                    indices[0],
                    reasons.ORPHAN_ONLY_PERSON_IN_HOME
                )
                continue

            # --------------------------------------------------
            # SAME_NAME_IN_SAME_HOUSE
            # --------------------------------------------------
            for name, g in valid_grp.groupby("_name_norm"):
                if name and len(g) > 1:
                    for idx in g.index:
                        _add_reason(
                            df,
                            idx,
                            reasons.SAME_NAME_IN_SAME_HOUSE
                        )

            # --------------------------------------------------
            # TWO_WIVES_SAME_HUSBAND (EXACT MATCH ONLY)
            # --------------------------------------------------
            wives = valid_grp[
                (valid_grp["gender"].astype(str).str.upper() == "F") &
                (~valid_grp["_husband_norm"].isin(INVALID_VALUES))
            ]

            husband_map = {}

            for idx in wives.index:
                h = df.at[idx, "_husband_norm"]
                husband_map.setdefault(h, []).append(idx)

            for h, idxs in husband_map.items():
                if len(idxs) > 1:
                    for idx in idxs:
                        _add_reason(
                            df,
                            idx,
                            reasons.TWO_WIVES_SAME_HUSBAND
                        )

            # --------------------------------------------------
            # FAMILY RELATION CHECK (PER PERSON)
            # --------------------------------------------------
            names = set(valid_grp["_name_norm"])
            fathers = list(valid_grp["_father_norm"])
            husbands = set(valid_grp["_husband_norm"])

            has_relation = {}

            for idx in indices:
                row = df.loc[idx]
                valid = False

                # Father → child
                if row["_father_norm"] and row["_father_norm"] in names:
                    valid = True

                # Mother → child
                if row["_mother_norm"] and row["_mother_norm"] in names:
                    valid = True

                # Wife → husband
                if row["_husband_norm"] and row["_husband_norm"] in names:
                    valid = True

                # Widow case (father name == husband)
                if row["_father_norm"] and row["_father_norm"] in husbands:
                    valid = True

                # Siblings (same father)
                if (
                    row["_father_norm"]
                    and fathers.count(row["_father_norm"]) > 1
                ):
                    valid = True

                has_relation[idx] = valid

            # --------------------------------------------------
            # ✅ FINAL: ADOPTED_NO_RELATIVE (PERSON LEVEL)
            # --------------------------------------------------
            for idx, is_related in has_relation.items():
                if not is_related:
                    _add_reason(
                        df,
                        idx,
                        reasons.ADOPTED_NO_RELATIVE
                    )
