# Hyderabad contra-flow bus (Cyberabad Contra-Flow BRTS)

Telugu reel, about 75 s: HeyGen avatar for lines 1, 11 and 12; motion-graphics clips for lines 2–10.

## Build

1. Make the HeyGen render from the script below (12 paragraphs, blank line between each) and save it as `sources/heygen.mp4`.
2. `python3 tools/build_reel.py videos/hyderabad-contraflow/edl.json`
   (`--draft` builds without the HeyGen file: placeholder avatar cards, estimated timing, silent.)

The graphics are in `clips/` (committed). To change them, edit `graphics/graphics.html` and run
`node videos/hyderabad-contraflow/graphics/render.mjs [clip names]` (needs Playwright with Chromium, and ffmpeg).
Graphics keep to y 300–1330 so they clear the corner badge and the captions.

Thumbnail / cover: `node videos/hyderabad-contraflow/graphics/thumbnail.mjs [seconds]` takes the avatar frame at that
time in `sources/heygen.mp4` (default 0.4 s) and writes `out/contraflow-thumbnail.png` plus a 3:4 grid-crop preview.

## HeyGen script (numbers spelled out so the avatar reads them right)

```
ఐటీ ఎంప్లాయీస్‌కి గుడ్ న్యూస్! ఇక జేఎన్టీయూ నుంచి రాయదుర్గంకి ఫ్రీ బస్, అది కూడా రాంగ్ రూట్‌లో, ట్రాఫిక్ లేకుండా!

దీని పేరు కాంట్రా-ఫ్లో బీఆర్టీఎస్. సైబరాబాద్ పోలీస్ కొత్త పైలట్ ప్రాజెక్ట్.

కూకట్‌పల్లి జేఎన్టీయూ నుంచి మలేషియన్ టౌన్‌షిప్, కేపీహెచ్‌బీ నాలుగో ఫేజ్, సిద్ధి వినాయక నగర్, సైబర్ టవర్స్ మీదుగా రాయదుర్గం వరకు, ఏడు కిలోమీటర్లు.

మియాపూర్, బాచుపల్లి, ప్రగతి నగర్, కూకట్‌పల్లి, కేపీహెచ్‌బీ నుంచి వచ్చే ఐటీ ఎంప్లాయీస్‌కి చాలా యూజ్.

రాయదుర్గం చుట్టూ ఐదు కిలోమీటర్లలో దాదాపు నాలుగు లక్షల మంది పని చేస్తారు. ఈ కారిడార్‌లో గంటకు ఆరు వేల వెహికల్స్, అందులో డెబ్బై ఐదు శాతం ప్రైవేట్ వెహికల్సే.

ఇప్పుడు మార్నింగ్ నలభై ఐదు నిమిషాలు, ఈవెనింగ్ యాభై ఐదు నిమిషాలు ట్రాఫిక్‌లోనే పోతుంది.

రోడ్డుకి ఆపోజిట్ సైడ్‌లో బస్సుల కోసమే సెపరేట్ లేన్. మధ్యలో జామ్‌లు, సిగ్నల్స్ ఏమీ ఉండవు.

దాంతో ఇరవై నిమిషాలు సేవ్! దాదాపు ముప్పై నిమిషాల్లో ఆఫీస్‌కి!

కార్‌లో ట్రాఫిక్‌లో ఇరుక్కుపోయినవాళ్లు పక్కన బస్ జూమ్ అని వెళ్తుంటే, నెక్స్ట్ డే బస్ ఎక్కుతారు అని పోలీస్ ప్లాన్!

కానీ గుర్తుంచుకోండి, ఆ లేన్ బస్సుల కోసమే. కార్, బైక్‌తో వెళ్లకండి, రాంగ్ సైడ్ డ్రైవింగ్ చలాన్ పడుద్ది!

ఐటీ కంపెనీలు, ఎంప్లాయీస్ అందరూ సపోర్ట్ చేస్తేనే ఇది సక్సెస్ అవుతుంది అని పోలీసులు చెప్పారు.

ఒక్క వారంలో స్టార్ట్ అవుతుంది. మీరు ఈ బస్ ఎక్కుతారా? కామెంట్స్‌లో చెప్పండి, మరిన్ని స్విఫ్ట్ ఫ్యాక్ట్స్ కోసం ఫాలో అవ్వండి!
```

## Shot list

| # | Kind | Clip | Shows |
| --- | --- | --- | --- |
| 1 | avatar | | hook: free bus, wrong route, no traffic |
| 2 | screen | `g_intro` | CONTRA-FLOW BRTS title, bus in the opposite-side lane |
| 3 | screen | `g_route` | route JNTU → Malaysian Township → KPHB 4th Phase → Siddhi Vinayaka Nagar → Cyber Towers → Raidurgam, 7 KM |
| 4 | screen | `g_areas` | Miyapur, Bachupally, Pragathi Nagar, Kukatpally, KPHB → JNTU |
| 5 | screen | `g_stats` | 4,00,000 employees · 6,000 vehicles/hour · 75% private |
| 6 | screen | `g_time` | morning 45 MIN, evening 55 MIN |
| 7 | screen | `g_how` | top view: jammed lanes vs contra-flow bus lane; NO JAMS, NO SIGNALS |
| 8 | screen | `g_saved` | 45–55 vs ~30 MIN, ≈20 MIN SAVED |
| 9 | screen | `g_carbus` | annoyed car in the jam, bus passes, NEXT DAY... BUS! |
| 10 | screen | `g_busonly` | car tries the bus lane: red cross, NO CARS · NO BIKES, WRONG SIDE = CHALLAN |
| 11 | avatar | | police appeal to IT companies and employees |
| 12 | avatar | | starts in a week; comment and follow |

## Facts and sources

- Cyberabad Police pilot: a contra-flow BRTS on a 7 km JNTU (Kukatpally) – Raidurgam stretch via Malaysian Township,
  KPHB 4th Phase, Siddhi Vinayaka Nagar and Cyber Towers; buses use a dedicated lane on the opposite side of the road.
  Free for IT employees; to start within a week (announced around 28 Nov 2026). Serves commuters from Miyapur,
  Bachupally, Pragathi Nagar, Kukatpally, JNTU and KPHB.
- About 4 lakh employees within 5 km of Raidurgam; about 6,000 vehicles/hour on the corridor, 75% private;
  45 min morning and 55 min evening today; the bus is expected to save about 20 minutes (to about 30 minutes).
- Sources: ETV Telangana news report (used only as reference; none of its footage is used),
  [Deccan Chronicle](https://www.deccanchronicle.com/southern-states/telangana/cyberabad-to-launch-contra-flow-bus-service-within-a-week-2008668),
  [Telangana Today](https://telanganatoday.com/cyberabad-plans-7-km-counterflow-brt-pilot-to-ease-congestion-on-it-corridor),
  [NewsMeter](https://newsmeter.in/hyderabad/what-is-new-traffic-experiment-that-cyberabad-police-is-trying-on-jntufinancial-district-route-776615).
- Left out: the London "97%" comparison (doesn't match London's figures) and "25% faster" (doesn't match 55 → 30 min).
- Before posting: if the service has started, change line 12 to "ఇప్పుడు స్టార్ట్ అయ్యింది!".
