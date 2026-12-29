"""Voice cues for the Kashi-Ayodhya train reel, in seconds of the HeyGen file, from Whisper word times
(transcript_heygen.json) + 0.12 s and the pause map (pauses.txt); line starts are the speech starts. render.py maps
them to output time with s2o().

What HeyGen actually said differs from the doc script in three places: the hook says "పోయేలోపు" (not "చచ్చేలోపు"),
part 07 adds "మాత్రమే", and the CTA is "ఇంకా ఏ తీర్థయాత్రలకు పోయిన్రు? కామెంట్స్ ల రాయండి. ఫ్రెండ్స్ కి, ఫ్యామిలీకి
షేర్ చేయండి." (no "ఈ ఆరింట్ల…" question, no spoken follow). Captions follow the recording."""

CUES_SRC = dict(
    # 01 Hook (on camera)
    l1=0.90, amma=1.11, annada=1.69, poyelopu=2.55, kashi1=4.23,
    # 02 Lead
    l2=5.98, train=6.87, january=7.63, mana=8.09, kharchu=9.66, last=10.20,
    # 03 Body 1
    l3=11.53, amma3=12.44, secbad=13.96, list=16.48, marnade=17.73, puri=18.32, konark=19.58, aido=21.06,
    kashi3=21.94, harathi=23.97,
    # 04 Open loop
    l4=25.27, ayodhya4=25.70, eppudu=26.96,
    # 05 Body 2
    l5=27.81, ayodhya5=28.54, edo=29.99, prayag=30.64, sangam=31.92, enimido=33.32, baidyanath=34.09, padi=35.67,
    kshetralu=36.32, hotel=37.43, bhojanam=37.96, kalipi=38.46,
    # 06 Open loop
    l6=39.82, twist=40.57, inthaku=41.30, kharchu6=42.25,
    # 07 Body 3
    l7=43.20, bangaram=43.81, takkuva=44.51, threeac=45.23, price=46.34, sleeper=48.14, twoac=48.79, full=49.33,
    threeac2=49.92, migilinay=51.31, comment_link=51.91, link=52.40, book=52.86,
    # 08 CTA (on camera)
    l8=54.23, theertha=55.22, poyinru=56.02, comments=56.64, friends=57.68, family=58.25, share=58.89,
    speech_end=59.41,
)

KEEP = {2.03: 0.34, 4.89: 0.26, 10.76: 0.26, 24.69: 0.26, 27.21: 0.24, 39.17: 0.26, 42.68: 0.30, 53.55: 0.26}
# pause start (HeyGen s) -> pause kept (s); the beat after "అన్నదా…" and before each part stays a little longer

LINES = [  # (start, end) in HeyGen seconds, caption chunks in Telugu script
    (0.90, 4.89, ["మీ అమ్మ ఎప్పుడైనా", "అన్నదా…", "పోయేలోపు ఒక్కసారి", "కాశీ చూడాలిరా?"]),
    (5.98, 10.76, ["ఆ కోరిక తీర్చే ట్రైన్,", "ఈ జనవరిల", "మన స్టేషన్ నుంచే పోతది.", "ఖర్చెంతో", "లాస్ట్ ల చెప్త."]),
    (11.53, 24.69, ["జనవరి 20 న,", "అమ్మ ట్రైన్ ఎక్కుతది.", "సికింద్రాబాద్ తో పాటు", "ఇంకా చాలా స్టేషన్లు,",
                    "లిస్ట్ కామెంట్స్ ల పెడ్త.", "మర్నాడే", "పూరీ జగన్నాథుడు,", "కోణార్క్ సూర్య దేవాలయం.", "ఐదో రోజు,",
                    "కాశీ గంగ ఒడ్డున,", "అమ్మ కళ్లల్ల", "హారతి వెలుగు."]),
    (25.27, 27.21, ["మరి అయోధ్య రామయ్య", "దర్శనం ఎప్పుడు?"]),
    (27.81, 39.17, ["ఆరో రోజు", "అయోధ్య రామయ్య దర్శనం.", "ఏడో రోజు", "ప్రయాగ్‌రాజ్ త్రివేణి సంగమంల", "పుణ్యస్నానం.",
                    "ఎనిమిదో రోజు", "బైద్యనాథ్ జ్యోతిర్లింగం.", "పది రోజుల్ల", "ఆరు క్షేత్రాలు,", "హోటల్, భోజనం",
                    "అన్నీ కలిపి!"]),
    (39.82, 42.68, ["ఇక్కడే అసలు ట్విస్ట్…", "ఇంతకు", "యాత్ర ఖర్చెంత?"]),
    (43.20, 53.55, ["పావు తులం బంగారం", "కన్నా తక్కువ!", "త్రీ ఏసీ ల ఒక్కరికి", "₹26,400.", "స్లీపర్, టూ ఏసీ ఫుల్,",
                    "త్రీ ఏసీ సీట్లే మాత్రమే", "మిగిలినయ్!", "కామెంట్ ల లింక్ పెడ్త,", "బుక్ చేస్కోండి!"]),
    (54.23, 59.41, ["ఇంకా ఏ తీర్థయాత్రలకు", "పోయిన్రు?", "కామెంట్స్ ల రాయండి!", "ఫ్రెండ్స్ కి, ఫ్యామిలీకి",
                    "షేర్ చేయండి!"]),
]
