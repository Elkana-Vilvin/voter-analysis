import os
import pandas as pd


# --------------------------------------------------
# INTERNAL HELPERS
# --------------------------------------------------

def _norm(x):
    if pd.isna(x):
        return ""
    return str(x).strip().upper()


def _location_context(df):
    parts = sorted(df["part_no"].dropna().astype(str).unique())
    assemblies = sorted(
        df["assembly"]
        .dropna()
        .astype(str)
        .str.extract(r"(\d+)", expand=False)
        .dropna()
        .unique()
    )

    part_txt = f"part(s) {parts}" if parts else ""
    asm_txt = f"assembly {assemblies}" if assemblies else ""

    if part_txt and asm_txt:
        return f"in {part_txt} inside {asm_txt}"
    if asm_txt:
        return f"in {asm_txt}"
    return ""
# postgres 


# --------------------------------------------------
# EXPLANATION ENGINE (TEXT UPDATED ONLY)
# --------------------------------------------------

def _explanation_1(row, df, reason):
    sn = int(row["serial_no"])
    name = row.get("name", "").strip() or "Voter"
    house = row.get("house_no", "")
    street = row.get("street", "")
    booth = row.get("part_no", "")

    # ---------------- GLOBAL ----------------
    if reason == "EPIC_ID_MISSING":
        return "Check EPIC ID in voter list PDF."

    if reason == "DUPLICATE_EPIC_ID":
        matches = df[df["epic_id"] == row["epic_id"]]
        serials = matches["serial_no"].astype(int).tolist()
        location = _location_context(matches)

        return (
            f"Same EPIC ID found multiple times. Appears at serial numbers "
            f"{serials} {location}. Needs verification."
        )

    if reason == "DUPLICATE_DETAILS":
        matches = df[
            (df["name"].apply(_norm) == _norm(row["name"])) &
            (df["father_name"].apply(_norm) == _norm(row["father_name"])) &
            (df["mother_name"].apply(_norm) == _norm(row["mother_name"])) &
            (df["husband_name"].apply(_norm) == _norm(row["husband_name"])) &
            (df["age"] == row["age"]) &
            (df["house_no"].apply(_norm) == _norm(row["house_no"]))
        ]

        serials = matches["serial_no"].astype(int).tolist()
        booths = matches["part_no"].astype(str).unique().tolist()
        assemblies = matches["assembly"].astype(str).unique().tolist()

        return (
            "Voter details repeated multiple times. "
            "Same name, relationship name, age and house number found in multiple places "
            f"with same or different EPIC IDs. Appears at serial numbers {serials}, "
            f"booths {booths}, assemblies {assemblies}."
        )

    # ---------------- FAMILY ----------------
    if reason == "ORPHAN_ONLY_PERSON_IN_HOME":
        return (
            f"{name} seems to be the only voter listed under house number {house}. "
            "Check if house number is valid, voter is valid, and what happened to "
            "other family members’ entries in the voter list."
        )

    if reason == "ADOPTED_NO_RELATIVE":
        return (
            f"Voter does not seem to have any family relationship with any other voter "
            f"in house number {house} on street '{street}'."
        )

    if reason == "SAME_NAME_IN_SAME_HOUSE":
        return (
            f"Multiple voters in house number {house} on street '{street}' "
            "share the same name. Needs verification."
        )

    # ---------------- BULK ----------------
    if reason == "BULK_10_PLUS":
        count = df[
            (df["house_no"] == row["house_no"]) &
            (df["street"] == row["street"])
        ].shape[0]

        return (
            f"House number {house} on street '{street}' contains {count} voters. "
            "Needs verification."
        )

    # ---------------- ADDRESS ----------------
    if reason == "HOUSE_NO_UNAVAILABLE":
        return "Check if house number is missing in the voter list PDF."

    if reason == "INVALID_HOUSE_NO":
        return "Check house number in voter list PDF."

    # ---------------- AGE ----------------
    if reason == "AGE_ZERO_OR_INVALID":
        return "Check age in voter list PDF and verify voter age."

    if reason == "UNDER_18":
        return "Voter age is below eligible voting age. Verify age in voter list PDF."

    # ---------------- NAME ----------------
    if reason == "NAME_MISSING":
        return "Check name in voter list PDF."

    return f"Check voter details for rule: {reason}."


# --------------------------------------------------
# CSV OUTPUTS (UNCHANGED)
# --------------------------------------------------

def write_outputs(df, output_dir):
    os.makedirs(output_dir, exist_ok=True)
    df.to_csv(os.path.join(output_dir, "full_tagged_output.csv"), index=False)
    df[df["is_suspect"]].to_csv(
        os.path.join(output_dir, "suspects_only.csv"), index=False
    )
    print(f"[OK] CSV outputs written to {output_dir}")


# --------------------------------------------------
# EXCEL SUMMARY (UNCHANGED STRUCTURE)
# --------------------------------------------------

def write_excel_summary(df, output_dir, full_df):
    os.makedirs(output_dir, exist_ok=True)
    out_df = df.copy()

    out_df["TOTAL_FLAGS"] = out_df["suspect_reasons"].apply(len)
    out_df["FLAG_REASONS"] = out_df["suspect_reasons"].apply(
        lambda x: ", ".join(sorted(set(x)))
    )
    out_df["EXPLANATION_1"] = ""

    GLOBAL_REASONS = {
        "DUPLICATE_EPIC_ID",
        "DUPLICATE_DETAILS",
        "EPIC_ID_MISSING",
        "INVALID_EPIC_ID",
    }

    for idx, row in out_df.iterrows():
        if not row["suspect_reasons"]:
            continue

        explanations = []
        for reason in row["suspect_reasons"]:
            ctx_df = full_df if reason in GLOBAL_REASONS else out_df
            explanations.append(_explanation_1(row, ctx_df, reason))

        out_df.at[idx, "EXPLANATION_1"] = " | ".join(explanations)

    export_columns = [
        "serial_no", "epic_id", "name", "father_name", "mother_name",
        "husband_name", "other_name", "house_no", "street",
        "part_no", "assembly", "age", "gender",
        "TOTAL_FLAGS", "FLAG_REASONS", "EXPLANATION_1",
    ]

    out_df = out_df[[c for c in export_columns if c in out_df.columns]]
    out_df.to_excel(
        os.path.join(output_dir, "suspect_summary.xlsx"),
        index=False
    )

    print("[OK] Excel summary written")
