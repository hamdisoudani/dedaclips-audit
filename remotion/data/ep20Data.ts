export interface Ep20Caption { text: string; speaker: "RIVAL" | "MERC" | "HOST"; startMs: number; endMs: number; timestampMs: number; confidence: number; }
export interface Ep20Shot { shot_id: number; name: string; startFrame: number; endFrame: number; durationFrames: number; startSec: number; endSec: number; }
export const EP20_FPS = 24;
export const EP20_TOTAL_FRAMES = 1203;
export const EP20_DURATION_SEC = 50.125;
export const EP20_SHOTS: Ep20Shot[] = [
  {
    "shot_id": 1,
    "name": "beat1_frame0_accusation",
    "startFrame": 0,
    "endFrame": 133,
    "durationFrames": 133,
    "startSec": 0.0,
    "endSec": 5.5417
  },
  {
    "shot_id": 2,
    "name": "beat2_2026_cold_rule",
    "startFrame": 133,
    "endFrame": 367,
    "durationFrames": 234,
    "startSec": 5.5417,
    "endSec": 15.2917
  },
  {
    "shot_id": 3,
    "name": "beat3_thermal_allegation",
    "startFrame": 367,
    "endFrame": 579,
    "durationFrames": 212,
    "startSec": 15.2917,
    "endSec": 24.125
  },
  {
    "shot_id": 4,
    "name": "beat4_mercedes_defense",
    "startFrame": 579,
    "endFrame": 704,
    "durationFrames": 125,
    "startSec": 24.125,
    "endSec": 29.3333
  },
  {
    "shot_id": 5,
    "name": "beat5_june_hot_test",
    "startFrame": 704,
    "endFrame": 895,
    "durationFrames": 191,
    "startSec": 29.3333,
    "endSec": 37.2917
  },
  {
    "shot_id": 6,
    "name": "beat6_kept_winning_title",
    "startFrame": 895,
    "endFrame": 1046,
    "durationFrames": 151,
    "startSec": 37.2917,
    "endSec": 43.5833
  },
  {
    "shot_id": 7,
    "name": "beat7_verdict_and_dm",
    "startFrame": 1046,
    "endFrame": 1203,
    "durationFrames": 157,
    "startSec": 43.5833,
    "endSec": 50.125
  }
];
export const EP20_CAPTIONS: Ep20Caption[] = [
  {
    "text": "Your",
    "speaker": "RIVAL",
    "startMs": 0,
    "endMs": 221,
    "timestampMs": 110,
    "confidence": 0.572
  },
  {
    "text": " engine",
    "speaker": "RIVAL",
    "startMs": 221,
    "endMs": 551,
    "timestampMs": 386,
    "confidence": 0.572
  },
  {
    "text": " literally",
    "speaker": "RIVAL",
    "startMs": 551,
    "endMs": 1048,
    "timestampMs": 800,
    "confidence": 0.572
  },
  {
    "text": " grows",
    "speaker": "RIVAL",
    "startMs": 1048,
    "endMs": 1323,
    "timestampMs": 1186,
    "confidence": 0.572
  },
  {
    "text": " when",
    "speaker": "RIVAL",
    "startMs": 1323,
    "endMs": 1544,
    "timestampMs": 1434,
    "confidence": 0.572
  },
  {
    "text": " it",
    "speaker": "RIVAL",
    "startMs": 1544,
    "endMs": 1654,
    "timestampMs": 1599,
    "confidence": 0.572
  },
  {
    "text": " gets",
    "speaker": "RIVAL",
    "startMs": 1654,
    "endMs": 1875,
    "timestampMs": 1764,
    "confidence": 0.572
  },
  {
    "text": " hot.",
    "speaker": "RIVAL",
    "startMs": 1875,
    "endMs": 2040,
    "timestampMs": 1958,
    "confidence": 0.572
  },
  {
    "text": " Relax.",
    "speaker": "MERC",
    "startMs": 2400,
    "endMs": 2896,
    "timestampMs": 2648,
    "confidence": 0.682
  },
  {
    "text": " It",
    "speaker": "MERC",
    "startMs": 2896,
    "endMs": 3094,
    "timestampMs": 2995,
    "confidence": 0.682
  },
  {
    "text": " passed",
    "speaker": "MERC",
    "startMs": 3094,
    "endMs": 3690,
    "timestampMs": 3392,
    "confidence": 0.682
  },
  {
    "text": " your",
    "speaker": "MERC",
    "startMs": 3690,
    "endMs": 4086,
    "timestampMs": 3888,
    "confidence": 0.682
  },
  {
    "text": " test",
    "speaker": "MERC",
    "startMs": 4086,
    "endMs": 4483,
    "timestampMs": 4284,
    "confidence": 0.682
  },
  {
    "text": " cold.",
    "speaker": "MERC",
    "startMs": 4483,
    "endMs": 4880,
    "timestampMs": 4682,
    "confidence": 0.682
  },
  {
    "text": " That",
    "speaker": "HOST",
    "startMs": 5542,
    "endMs": 5837,
    "timestampMs": 5690,
    "confidence": 0.734
  },
  {
    "text": " argument",
    "speaker": "HOST",
    "startMs": 5837,
    "endMs": 6428,
    "timestampMs": 6132,
    "confidence": 0.734
  },
  {
    "text": " just",
    "speaker": "HOST",
    "startMs": 6428,
    "endMs": 6724,
    "timestampMs": 6576,
    "confidence": 0.734
  },
  {
    "text": " defined",
    "speaker": "HOST",
    "startMs": 6724,
    "endMs": 7240,
    "timestampMs": 6982,
    "confidence": 0.734
  },
  {
    "text": " the",
    "speaker": "HOST",
    "startMs": 7240,
    "endMs": 7462,
    "timestampMs": 7351,
    "confidence": 0.734
  },
  {
    "text": " entire",
    "speaker": "HOST",
    "startMs": 7462,
    "endMs": 7905,
    "timestampMs": 7684,
    "confidence": 0.734
  },
  {
    "text": " 2026",
    "speaker": "HOST",
    "startMs": 7905,
    "endMs": 8200,
    "timestampMs": 8052,
    "confidence": 0.734
  },
  {
    "text": " Formula",
    "speaker": "HOST",
    "startMs": 8200,
    "endMs": 8717,
    "timestampMs": 8458,
    "confidence": 0.734
  },
  {
    "text": " One",
    "speaker": "HOST",
    "startMs": 8717,
    "endMs": 8939,
    "timestampMs": 8828,
    "confidence": 0.734
  },
  {
    "text": " season.",
    "speaker": "HOST",
    "startMs": 8939,
    "endMs": 9382,
    "timestampMs": 9160,
    "confidence": 0.734
  },
  {
    "text": " New",
    "speaker": "HOST",
    "startMs": 9902,
    "endMs": 10077,
    "timestampMs": 9990,
    "confidence": 0.827
  },
  {
    "text": " rules",
    "speaker": "HOST",
    "startMs": 10077,
    "endMs": 10368,
    "timestampMs": 10222,
    "confidence": 0.827
  },
  {
    "text": " cut",
    "speaker": "HOST",
    "startMs": 10368,
    "endMs": 10543,
    "timestampMs": 10456,
    "confidence": 0.827
  },
  {
    "text": " engine",
    "speaker": "HOST",
    "startMs": 10543,
    "endMs": 10892,
    "timestampMs": 10718,
    "confidence": 0.827
  },
  {
    "text": " compression",
    "speaker": "HOST",
    "startMs": 10892,
    "endMs": 11533,
    "timestampMs": 11212,
    "confidence": 0.827
  },
  {
    "text": " down",
    "speaker": "HOST",
    "startMs": 11533,
    "endMs": 11766,
    "timestampMs": 11650,
    "confidence": 0.827
  },
  {
    "text": " to",
    "speaker": "HOST",
    "startMs": 11766,
    "endMs": 11882,
    "timestampMs": 11824,
    "confidence": 0.827
  },
  {
    "text": " sixteen-to-one\u2014",
    "speaker": "HOST",
    "startMs": 11882,
    "endMs": 12926,
    "timestampMs": 12404,
    "confidence": 0.439
  },
  {
    "text": " measured",
    "speaker": "HOST",
    "startMs": 12926,
    "endMs": 13622,
    "timestampMs": 13274,
    "confidence": 0.439
  },
  {
    "text": " cold,",
    "speaker": "HOST",
    "startMs": 13622,
    "endMs": 13894,
    "timestampMs": 13758,
    "confidence": 0.741
  },
  {
    "text": " in",
    "speaker": "HOST",
    "startMs": 13894,
    "endMs": 14030,
    "timestampMs": 13962,
    "confidence": 0.741
  },
  {
    "text": " the",
    "speaker": "HOST",
    "startMs": 14030,
    "endMs": 14234,
    "timestampMs": 14132,
    "confidence": 0.741
  },
  {
    "text": " garage.",
    "speaker": "HOST",
    "startMs": 14234,
    "endMs": 14642,
    "timestampMs": 14438,
    "confidence": 0.741
  },
  {
    "text": " Rivals",
    "speaker": "HOST",
    "startMs": 15292,
    "endMs": 15656,
    "timestampMs": 15474,
    "confidence": 0.803
  },
  {
    "text": " suspected",
    "speaker": "HOST",
    "startMs": 15656,
    "endMs": 16202,
    "timestampMs": 15929,
    "confidence": 0.803
  },
  {
    "text": " Mercedes",
    "speaker": "HOST",
    "startMs": 16202,
    "endMs": 16687,
    "timestampMs": 16444,
    "confidence": 0.803
  },
  {
    "text": " engineered",
    "speaker": "HOST",
    "startMs": 16687,
    "endMs": 17294,
    "timestampMs": 16990,
    "confidence": 0.803
  },
  {
    "text": " alloys",
    "speaker": "HOST",
    "startMs": 17294,
    "endMs": 17658,
    "timestampMs": 17476,
    "confidence": 0.803
  },
  {
    "text": " that",
    "speaker": "HOST",
    "startMs": 17658,
    "endMs": 17901,
    "timestampMs": 17780,
    "confidence": 0.803
  },
  {
    "text": " expanded",
    "speaker": "HOST",
    "startMs": 17901,
    "endMs": 18386,
    "timestampMs": 18144,
    "confidence": 0.803
  },
  {
    "text": " under",
    "speaker": "HOST",
    "startMs": 18386,
    "endMs": 18689,
    "timestampMs": 18538,
    "confidence": 0.803
  },
  {
    "text": " race",
    "speaker": "HOST",
    "startMs": 18689,
    "endMs": 18932,
    "timestampMs": 18810,
    "confidence": 0.803
  },
  {
    "text": " heat\u2014",
    "speaker": "HOST",
    "startMs": 18932,
    "endMs": 19314,
    "timestampMs": 19123,
    "confidence": 0.694
  },
  {
    "text": " squeezing",
    "speaker": "HOST",
    "startMs": 19314,
    "endMs": 20172,
    "timestampMs": 19743,
    "confidence": 0.694
  },
  {
    "text": " harder",
    "speaker": "HOST",
    "startMs": 20172,
    "endMs": 20498,
    "timestampMs": 20335,
    "confidence": 0.753
  },
  {
    "text": " on",
    "speaker": "HOST",
    "startMs": 20498,
    "endMs": 20606,
    "timestampMs": 20552,
    "confidence": 0.753
  },
  {
    "text": " track",
    "speaker": "HOST",
    "startMs": 20606,
    "endMs": 20878,
    "timestampMs": 20742,
    "confidence": 0.753
  },
  {
    "text": " than",
    "speaker": "HOST",
    "startMs": 20878,
    "endMs": 21095,
    "timestampMs": 20986,
    "confidence": 0.753
  },
  {
    "text": " it",
    "speaker": "HOST",
    "startMs": 21095,
    "endMs": 21203,
    "timestampMs": 21149,
    "confidence": 0.753
  },
  {
    "text": " ever",
    "speaker": "HOST",
    "startMs": 21203,
    "endMs": 21421,
    "timestampMs": 21312,
    "confidence": 0.753
  },
  {
    "text": " measured",
    "speaker": "HOST",
    "startMs": 21421,
    "endMs": 21855,
    "timestampMs": 21638,
    "confidence": 0.753
  },
  {
    "text": " cold.",
    "speaker": "HOST",
    "startMs": 21855,
    "endMs": 22072,
    "timestampMs": 21964,
    "confidence": 0.753
  },
  {
    "text": " That's",
    "speaker": "RIVAL",
    "startMs": 22512,
    "endMs": 22735,
    "timestampMs": 22624,
    "confidence": 0.959
  },
  {
    "text": " basically",
    "speaker": "RIVAL",
    "startMs": 22735,
    "endMs": 23136,
    "timestampMs": 22935,
    "confidence": 0.959
  },
  {
    "text": " cheating.",
    "speaker": "RIVAL",
    "startMs": 23136,
    "endMs": 23492,
    "timestampMs": 23314,
    "confidence": 0.959
  },
  {
    "text": " No.",
    "speaker": "MERC",
    "startMs": 24125,
    "endMs": 24332,
    "timestampMs": 24228,
    "confidence": 0.818
  },
  {
    "text": " That's",
    "speaker": "MERC",
    "startMs": 24332,
    "endMs": 24850,
    "timestampMs": 24591,
    "confidence": 0.818
  },
  {
    "text": " physics.",
    "speaker": "MERC",
    "startMs": 24850,
    "endMs": 25575,
    "timestampMs": 25212,
    "confidence": 0.818
  },
  {
    "text": " And",
    "speaker": "MERC",
    "startMs": 25575,
    "endMs": 25885,
    "timestampMs": 25730,
    "confidence": 0.818
  },
  {
    "text": " the",
    "speaker": "MERC",
    "startMs": 25885,
    "endMs": 26196,
    "timestampMs": 26040,
    "confidence": 0.818
  },
  {
    "text": " FIA",
    "speaker": "MERC",
    "startMs": 26196,
    "endMs": 26507,
    "timestampMs": 26352,
    "confidence": 0.818
  },
  {
    "text": " called",
    "speaker": "MERC",
    "startMs": 26507,
    "endMs": 27128,
    "timestampMs": 26818,
    "confidence": 0.818
  },
  {
    "text": " it",
    "speaker": "MERC",
    "startMs": 27128,
    "endMs": 27335,
    "timestampMs": 27232,
    "confidence": 0.818
  },
  {
    "text": " legal",
    "speaker": "MERC",
    "startMs": 27335,
    "endMs": 27853,
    "timestampMs": 27594,
    "confidence": 0.818
  },
  {
    "text": " as",
    "speaker": "MERC",
    "startMs": 27853,
    "endMs": 28060,
    "timestampMs": 27956,
    "confidence": 0.818
  },
  {
    "text": " written.",
    "speaker": "MERC",
    "startMs": 28060,
    "endMs": 28785,
    "timestampMs": 28422,
    "confidence": 0.818
  },
  {
    "text": " Ferrari,",
    "speaker": "HOST",
    "startMs": 29333,
    "endMs": 29959,
    "timestampMs": 29646,
    "confidence": 0.915
  },
  {
    "text": " Audi,",
    "speaker": "HOST",
    "startMs": 29959,
    "endMs": 30317,
    "timestampMs": 30138,
    "confidence": 0.915
  },
  {
    "text": " and",
    "speaker": "HOST",
    "startMs": 30317,
    "endMs": 30586,
    "timestampMs": 30452,
    "confidence": 0.915
  },
  {
    "text": " Honda",
    "speaker": "HOST",
    "startMs": 30586,
    "endMs": 31033,
    "timestampMs": 30810,
    "confidence": 0.915
  },
  {
    "text": " pushed",
    "speaker": "HOST",
    "startMs": 31033,
    "endMs": 31570,
    "timestampMs": 31302,
    "confidence": 0.915
  },
  {
    "text": " back",
    "speaker": "HOST",
    "startMs": 31570,
    "endMs": 31928,
    "timestampMs": 31749,
    "confidence": 0.915
  },
  {
    "text": " hard.",
    "speaker": "HOST",
    "startMs": 31928,
    "endMs": 32286,
    "timestampMs": 32107,
    "confidence": 0.915
  },
  {
    "text": " So",
    "speaker": "HOST",
    "startMs": 32286,
    "endMs": 32465,
    "timestampMs": 32376,
    "confidence": 0.915
  },
  {
    "text": " on",
    "speaker": "HOST",
    "startMs": 32465,
    "endMs": 32644,
    "timestampMs": 32555,
    "confidence": 0.915
  },
  {
    "text": " June",
    "speaker": "HOST",
    "startMs": 32644,
    "endMs": 33002,
    "timestampMs": 32823,
    "confidence": 0.915
  },
  {
    "text": " first,",
    "speaker": "HOST",
    "startMs": 33002,
    "endMs": 33450,
    "timestampMs": 33226,
    "confidence": 0.915
  },
  {
    "text": " the",
    "speaker": "HOST",
    "startMs": 33450,
    "endMs": 33718,
    "timestampMs": 33584,
    "confidence": 0.915
  },
  {
    "text": " FIA",
    "speaker": "HOST",
    "startMs": 33718,
    "endMs": 33987,
    "timestampMs": 33853,
    "confidence": 0.915
  },
  {
    "text": " added",
    "speaker": "HOST",
    "startMs": 33987,
    "endMs": 34434,
    "timestampMs": 34210,
    "confidence": 0.915
  },
  {
    "text": " a",
    "speaker": "HOST",
    "startMs": 34434,
    "endMs": 34613,
    "timestampMs": 34524,
    "confidence": 0.915
  },
  {
    "text": " brand-new",
    "speaker": "HOST",
    "startMs": 34613,
    "endMs": 35319,
    "timestampMs": 34966,
    "confidence": 0.845
  },
  {
    "text": " 130-degree",
    "speaker": "HOST",
    "startMs": 35319,
    "endMs": 36113,
    "timestampMs": 35716,
    "confidence": 0.845
  },
  {
    "text": " hot",
    "speaker": "HOST",
    "startMs": 36113,
    "endMs": 36336,
    "timestampMs": 36224,
    "confidence": 0.919
  },
  {
    "text": " test.",
    "speaker": "HOST",
    "startMs": 36336,
    "endMs": 36633,
    "timestampMs": 36484,
    "confidence": 0.919
  },
  {
    "text": " And",
    "speaker": "HOST",
    "startMs": 37292,
    "endMs": 37488,
    "timestampMs": 37390,
    "confidence": 0.723
  },
  {
    "text": " then?",
    "speaker": "HOST",
    "startMs": 37488,
    "endMs": 37750,
    "timestampMs": 37619,
    "confidence": 0.723
  },
  {
    "text": " Mercedes",
    "speaker": "HOST",
    "startMs": 37750,
    "endMs": 38273,
    "timestampMs": 38012,
    "confidence": 0.723
  },
  {
    "text": " kept",
    "speaker": "HOST",
    "startMs": 38273,
    "endMs": 38534,
    "timestampMs": 38404,
    "confidence": 0.723
  },
  {
    "text": " winning",
    "speaker": "HOST",
    "startMs": 38534,
    "endMs": 38992,
    "timestampMs": 38763,
    "confidence": 0.723
  },
  {
    "text": " anyway\u2014",
    "speaker": "HOST",
    "startMs": 38992,
    "endMs": 39779,
    "timestampMs": 39386,
    "confidence": 0.601
  },
  {
    "text": " and",
    "speaker": "HOST",
    "startMs": 39779,
    "endMs": 40172,
    "timestampMs": 39976,
    "confidence": 0.601
  },
  {
    "text": " Kimi",
    "speaker": "HOST",
    "startMs": 40172,
    "endMs": 40432,
    "timestampMs": 40302,
    "confidence": 0.644
  },
  {
    "text": " Antonelli",
    "speaker": "HOST",
    "startMs": 40432,
    "endMs": 41016,
    "timestampMs": 40724,
    "confidence": 0.644
  },
  {
    "text": " beat",
    "speaker": "HOST",
    "startMs": 41016,
    "endMs": 41275,
    "timestampMs": 41146,
    "confidence": 0.644
  },
  {
    "text": " Max",
    "speaker": "HOST",
    "startMs": 41275,
    "endMs": 41470,
    "timestampMs": 41372,
    "confidence": 0.644
  },
  {
    "text": " Verstappen",
    "speaker": "HOST",
    "startMs": 41470,
    "endMs": 42119,
    "timestampMs": 41794,
    "confidence": 0.644
  },
  {
    "text": " to",
    "speaker": "HOST",
    "startMs": 42119,
    "endMs": 42248,
    "timestampMs": 42183,
    "confidence": 0.644
  },
  {
    "text": " the",
    "speaker": "HOST",
    "startMs": 42248,
    "endMs": 42443,
    "timestampMs": 42346,
    "confidence": 0.644
  },
  {
    "text": " world",
    "speaker": "HOST",
    "startMs": 42443,
    "endMs": 42768,
    "timestampMs": 42606,
    "confidence": 0.644
  },
  {
    "text": " title.",
    "speaker": "HOST",
    "startMs": 42768,
    "endMs": 43092,
    "timestampMs": 42930,
    "confidence": 0.644
  },
  {
    "text": " So",
    "speaker": "HOST",
    "startMs": 43583,
    "endMs": 43721,
    "timestampMs": 43652,
    "confidence": 0.807
  },
  {
    "text": " pick",
    "speaker": "HOST",
    "startMs": 43721,
    "endMs": 43996,
    "timestampMs": 43858,
    "confidence": 0.807
  },
  {
    "text": " one:",
    "speaker": "HOST",
    "startMs": 43996,
    "endMs": 44203,
    "timestampMs": 44100,
    "confidence": 0.807
  },
  {
    "text": " tainted",
    "speaker": "HOST",
    "startMs": 44203,
    "endMs": 44685,
    "timestampMs": 44444,
    "confidence": 0.807
  },
  {
    "text": " title,",
    "speaker": "HOST",
    "startMs": 44685,
    "endMs": 45030,
    "timestampMs": 44858,
    "confidence": 0.807
  },
  {
    "text": " or",
    "speaker": "HOST",
    "startMs": 45030,
    "endMs": 45167,
    "timestampMs": 45098,
    "confidence": 0.807
  },
  {
    "text": " rivals",
    "speaker": "HOST",
    "startMs": 45167,
    "endMs": 45581,
    "timestampMs": 45374,
    "confidence": 0.807
  },
  {
    "text": " crying",
    "speaker": "HOST",
    "startMs": 45581,
    "endMs": 45994,
    "timestampMs": 45788,
    "confidence": 0.807
  },
  {
    "text": " because",
    "speaker": "HOST",
    "startMs": 45994,
    "endMs": 46476,
    "timestampMs": 46235,
    "confidence": 0.807
  },
  {
    "text": " they",
    "speaker": "HOST",
    "startMs": 46476,
    "endMs": 46752,
    "timestampMs": 46614,
    "confidence": 0.807
  },
  {
    "text": " were",
    "speaker": "HOST",
    "startMs": 46752,
    "endMs": 47027,
    "timestampMs": 46890,
    "confidence": 0.807
  },
  {
    "text": " slow?",
    "speaker": "HOST",
    "startMs": 47027,
    "endMs": 47303,
    "timestampMs": 47165,
    "confidence": 0.807
  },
  {
    "text": " Send",
    "speaker": "HOST",
    "startMs": 47883,
    "endMs": 48129,
    "timestampMs": 48006,
    "confidence": 0.459
  },
  {
    "text": " this",
    "speaker": "HOST",
    "startMs": 48129,
    "endMs": 48376,
    "timestampMs": 48252,
    "confidence": 0.459
  },
  {
    "text": " to",
    "speaker": "HOST",
    "startMs": 48376,
    "endMs": 48499,
    "timestampMs": 48438,
    "confidence": 0.459
  },
  {
    "text": " a",
    "speaker": "HOST",
    "startMs": 48499,
    "endMs": 48622,
    "timestampMs": 48561,
    "confidence": 0.459
  },
  {
    "text": " Verstappen",
    "speaker": "HOST",
    "startMs": 48622,
    "endMs": 49238,
    "timestampMs": 48930,
    "confidence": 0.459
  },
  {
    "text": " fan.",
    "speaker": "HOST",
    "startMs": 49238,
    "endMs": 49423,
    "timestampMs": 49330,
    "confidence": 0.459
  }
];
