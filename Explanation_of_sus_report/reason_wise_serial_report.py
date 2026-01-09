import os
from collections import defaultdict


def generate_reason_wise_serial_report(df, output_dir):
    """
    Tamil reason-wise suspect summary report.
    Scope-aware (booth / assembly).
    """

    output_path = os.path.join(
        output_dir, "reason_wise_serial_report.txt"
    )

    # -------------------------------------------
    # BASIC COUNTS
    # -------------------------------------------
    total_voters = len(df)
    suspect_df = df[df["is_suspect"]]
    total_suspects = len(suspect_df)

    suspect_percentage = (
        (total_suspects / total_voters) * 100
        if total_voters > 0 else 0
    )

    # -------------------------------------------
    # SCOPE CONTEXT
    # -------------------------------------------
    assembly = (
        df["assembly"].iloc[0]
        if "assembly" in df.columns and not df.empty
        else ""
    )

    booth = (
        str(df["part_no"].iloc[0])
        if "part_no" in df.columns and df["part_no"].nunique() == 1
        else None
    )

    # -------------------------------------------
    # CATEGORY COLLECTIONS
    # -------------------------------------------
    orphan = []
    adopted = []
    bulk_10 = []
    dup_epic = []
    dup_details = []

    for _, row in suspect_df.iterrows():
        sno = int(row["serial_no"])
        reasons = set(row["suspect_reasons"])

        if "ORPHAN_ONLY_PERSON_IN_HOME" in reasons:
            orphan.append(sno)

        if "ADOPTED_NO_RELATIVE" in reasons:
            adopted.append(sno)

        if "BULK_10_PLUS" in reasons: # should be removed 
            bulk_10.append(sno)

        if "DUPLICATE_EPIC_ID" in reasons:
            dup_epic.append(sno)

        if "DUPLICATE_DETAILS" in reasons:
            dup_details.append(sno)

    # -------------------------------------------
    # WRITE REPORT (TAMIL)
    # -------------------------------------------
    with open(output_path, "w", encoding="utf-8") as f:

        # HEADER
        f.write("பாராளுமன்ற தொகுதி : " + str(assembly) + "\n")
        f.write("சட்டமன்ற தொகுதி : " + str(assembly) + "\n")

        if booth is not None:
            f.write("பூத் எண் : " + booth + "\n")

        f.write("\n")

        # TOTALS
        f.write(
            f"இந்த பகுதியில் வாக்காளர் பட்டியலில் மொத்தம் {total_voters} பேர் இருக்கிறார்கள்.\n\n"
        )

        f.write(
            f"இந்த பகுதியில் போலி வாக்காளர்கள் இருக்கலாம் என்று சந்தேகப்படுபவர்கள் :\n"
        )
        f.write(
            f"மொத்தம் {total_suspects} பேர்.\n"
        )
        f.write(
            f"இதன் சதவீதம் : {suspect_percentage:.2f}%\n\n"
        )

        f.write(
            "கீழ்க்கண்ட வாக்காளர் விவரங்களை நேரில் ஆய்வு செய்து "
            "உண்மை நிலையை உறுதி செய்யுமாறு கேட்டுக் கொள்கிறோம்.\n\n"
        )

        # ---------------------------------------
        # ORPHAN
        # ---------------------------------------
        f.write(
            f"ஒரு வீட்டில் ஒரே ஒரு வாக்காளராக {len(orphan)} பேர் இருக்கிறார்கள்.\n"
        )
        if orphan:
            f.write(
                "(விவரங்கள் : இந்த பூத்தில் உள்ள தனிப்பட்ட வீட்டு வாக்காளர்கள்)\n"
            )
        f.write("\n")

        # ---------------------------------------
        # ADOPTED
        # ---------------------------------------
        f.write(
            f"ஒரே வீட்டில் உறவினர் தொடர்பு இல்லாமல் {len(adopted)} பேர் இருக்கிறார்கள்.\n"
        )
        f.write(
            "இவர்களின் தந்தை / தாய் / கணவர் பெயர்கள் "
            "அந்த வீட்டில் உள்ள மற்றவர்களுடன் பொருந்தவில்லை.\n"
        )
        if adopted:
            f.write(
                "(விவரங்கள் : உறவினரில்லாத வாக்காளர்கள்)\n"
            )
        f.write("\n")

        # ---------------------------------------
        # BULK 10+
        # ---------------------------------------
        f.write(
            f"ஒரே வீட்டில் பத்துக்கும் மேற்பட்டவர்களாக {len(bulk_10)} பேர் இருக்கிறார்கள்.\n"
        )
        f.write(
            "உண்மையில் அந்த வீடு இருக்கிறதா, "
            "அத்தனை பேர் வசிக்கிறார்களா என்பதை சரிபார்க்கவும்.\n"
        )
        if bulk_10:
            f.write(
                "(விவரங்கள் : ஒரே வீட்டில் 10+ வாக்காளர்கள்)\n"
            )
        f.write("\n")

        # ---------------------------------------
        # DUPLICATE EPIC
        # ---------------------------------------
        f.write(
            f"இந்த பகுதியில் {len(dup_epic)} டூப்ளிகேட் வாக்காளர்கள் இருக்கிறார்கள்.\n"
        )
        f.write(
            "அதாவது ஒரே வாக்காளர் அடையாள அட்டை எண் "
            "பல இடங்களில் காணப்படுகிறது.\n"
        )
        if dup_epic:
            f.write(
                "(விவரங்கள் : ஒரே EPIC ID பல இடங்களில்)\n"
            )
        f.write("\n")

        # ---------------------------------------
        # DUPLICATE DETAILS
        # ---------------------------------------
        f.write(
            f"இந்த பகுதியில் {len(dup_details)} பேர் "
            "ஒரே விவரங்களுடன் பல இடங்களில் காணப்படுகிறார்கள்.\n"
        )
        f.write(
            "பெயர், உறவினர் பெயர், வயது, கதவு எண் "
            "பல இடங்களில் ஒரே மாதிரி உள்ளது.\n"
        )
        if dup_details:
            f.write(
                "(விவரங்கள் : ஒரே விவரங்கள் பல இடங்களில்)\n"
            )
        f.write("\n")

        f.write("நன்றி 🙏\n")

    print(
        f"[OK] Tamil reason-wise report written to {output_path}"
    )
