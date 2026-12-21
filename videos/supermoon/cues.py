"""Cue times (HeyGen-file seconds) and caption chunks for the Supermoon reel.

Line starts are the speech starts between pauses (pauses.txt); in-line cues are Whisper word starts
(transcript_heygen.json) + 0.12 s, since Whisper sets word starts a little early.
"""

CUES_SRC = dict(
    # 1 hook
    pea=0.91, batani=1.25, mayam1=3.00, nammatleda=4.14, chivarlo=5.21, trick1=5.68,
    # 2 the date
    daniki=6.67, best=7.12, december=7.97, d23=8.66, d24=9.24, saayantram=10.06,
    endukante=10.97, y2018=11.87, bhoomiki=13.38, atyanta=14.30, full_moon=15.78, supermoon=17.01,
    # 3 distance
    entha=17.98, sagatu=19.46, km27=20.51, kms=21.57, daggaraga=22.89, gap=23.58, rendu=24.33, pattestayi=25.15,
    # 4 size
    edadilo=26.01, chinna=27.06, pedda14=28.34, pedda=29.57, bright30=30.19, bright=31.47,
    # 5 2028
    miss=32.74, inta=33.62, y2028=35.03,
    # 6 the trick
    ippudu=36.69, trick2=37.08, suryastamayam=37.84, toorpu=38.97, choodandi=39.87, chandrudu=40.55, pedda2=41.60,
    kannu=42.73, moosi=43.36, cheyyi=43.94, chachi=44.27, batani2=44.88, leda=45.81, rayi=46.99, addam=47.35,
    mayam2_start=48.28, mayam2=48.87, aa_pedda=49.61, size=50.28, brain=51.21, magic=51.93,
    # 7 close
    meeru=52.98, ooru=53.39, comment=54.60, friends=55.51, share=56.70, rsf=57.30, subscribe=58.74, speech_end=59.52,
)

# caption chunks per spoken stretch: (start, end) in HeyGen seconds. Telugu script; English letters only for names
# (Supermoon, Ramu Swift Facts); English words the voice uses are written in Telugu script.
LINES = [
    (0.91, 3.66, ["ఒక్క బఠానీ గింజతో", "చంద్రుడిని మాయం చేయొచ్చు!"]),
    (4.14, 4.68, ["నమ్మట్లేదా?"]),
    (5.21, 6.21, ["చివర్లో ట్రిక్ చెప్తా."]),
    (6.67, 7.70, ["దానికి బెస్ట్ టైమ్,"]),
    (7.97, 10.56, ["డిసెంబర్ 23, 24", "సాయంత్రాలు."]),
    (10.97, 11.56, ["ఎందుకంటే,"]),
    (11.87, 16.58, ["2018 తర్వాత", "భూమికి అత్యంత దగ్గరగా", "వచ్చే ఫుల్ మూన్ ఇదే."]),
    (17.01, 17.54, ["Supermoon!"]),
    (17.98, 19.12, ["ఎంత దగ్గరగా అంటే,"]),
    (19.46, 23.19, ["సగటు దూరం కంటే", "27 వేల", "కిలోమీటర్లకు పైగా దగ్గరగా."]),
    (23.58, 25.55, ["ఆ గ్యాప్ లో", "రెండు భూములు పట్టేస్తాయి!"]),
    (26.01, 28.07, ["ఏడాదిలో అతి చిన్న", "ఫుల్ మూన్ కంటే,"]),
    (28.34, 32.32, ["14 శాతం వరకు పెద్దగా,", "30 శాతం వరకు", "బ్రైట్ గా ఉంటుంది."]),
    (32.74, 33.24, ["మిస్ అయితే?"]),
    (33.62, 36.15, ["ఇంత దగ్గరగా మళ్లీ", "2028 లోనే!"]),
    (36.69, 37.34, ["ఇప్పుడు ఆ ట్రిక్."]),
    (37.84, 40.10, ["సూర్యాస్తమయం తర్వాత", "తూర్పు వైపు చూడండి."]),
    (40.55, 42.39, ["చంద్రుడు చాలా", "పెద్దగా కనిపిస్తాడు."]),
    (42.73, 43.64, ["ఒక కన్ను మూసి,"]),
    (43.94, 44.62, ["చెయ్యి చాచి,"]),
    (44.88, 47.82, ["బఠానీ గింజ లేదా", "ఏదైనా చిన్న రాయి", "అడ్డం పెట్టండి."]),
    (48.28, 49.25, ["చంద్రుడు మాయం!"]),
    (49.61, 50.58, ["ఆ పెద్ద సైజ్,"]),
    (50.94, 52.42, ["మన బ్రెయిన్ చేసే మ్యాజిక్."]),
    (52.98, 54.31, ["మీరు ఏ ఊరి నుంచి", "చూస్తున్నారు?"]),
    (54.60, 55.19, ["కామెంట్ చేయండి."]),
    (55.51, 59.52, ["మీ ఫ్రెండ్స్, ఫ్యామిలీకి", "షేర్ చేసి,", "Ramu Swift Facts ని", "సబ్‌స్క్రైబ్ చేయండి!"]),
]
