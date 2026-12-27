"""The songs, for gen_music.py. They're the Atari 7800 game's own four, whose tunes, riffs and bass lines are kept, played by all nine of the
OPL2's channels, with new second halves; the title's is made from Song 1's tune. Sectors 1 and 4 have Picket (Song 2 there), 2 and 5 Patrol
(Song 1), 3 Belt (Song 3), and Boss is every Guardian's, and the last sector's.

A song is sections, played in order; the parts of a section play at once.

  chords  a bar each, between |
  lead    a tune: note:sixteenths, r for a rest; bars between |
  two     the second guitar: "twin" (a harmony under the lead), "echo" (the lead again, three sixteenths late),
          or bars' patterns, taken in turn: then the arpeggio's channel plays the fifth over it
  pad     the chord, held: the default where there's a tune. pad="" for none
  arp     patterns of 1 to 6, the chord's notes from its root up, on the channel the fifth would have
  counter or a second tune there, under the lead
  bass    patterns too. In a pattern, a character is a sixteenth: R root, O its octave, 5 fifth, 3 third, 2 second, 4 fourth,
          a a step up to the next chord's root, - hold, . rest
  kit     two lines: K kick, S snare, T M L toms / h hat, o open, C crash. Either may be a list, a bar each
  fill    the kit of the section's last bar
  ins     instruments, by part
  speed   frames a sixteenth: 5 is 180 beats a minute, 6 is 150, 7 is 129
"""
NONE = "................"
EIGHTS = "h.h.h.h.h.h.h.h."
DRIVE = "h.hhh.hhh.hhh.o."
OFF = "..o...o...o...o."
ROCK = "K.K.S..K..K.S..."
FOUR = "K...S...K...S..."
ROLL = "K.K.S.SSS.SSTTML"
BIGROLL = "S.SSS.SSTTMMLLLL"
CHUG = "RRR.RRR.RRR.RR5R"
RISE = "1.2.3.4.3.2.1.2."
SPIN = "1234543212345432"
SPARK = "4.5.6.5.4.5.6.5."
STABS = "x..x..x...x..x.."
WALK = "R.3.2.5.R.3.2.5."          # Song 1's bass: C E D G

# ---- Patrol: Song 1. C, then all of it again in D
MOTIF_C = "C5:2 E5:2 D5:2 C5:2 C5:2 E5:2 G5:2 E5:2|C5:2 E5:2 D5:2 C5:2 C5:2 E5:2 F5:2 E5:2"
MOTIF_D = "D5:2 F#5:2 E5:2 D5:2 D5:2 F#5:2 A5:2 F#5:2|D5:2 F#5:2 E5:2 D5:2 D5:2 F#5:2 G5:2 F#5:2"
PATROL_A = dict(chords="C|C|C|C|D|D|D|D", two="echo", arp=["1.3.4.3.1.3.4.3."], bass=[WALK], kit=[FOUR, EIGHTS], fill=[ROLL, NONE], ins=dict(two="epiano", arp="sequence"),
                lead=MOTIF_C + "|G5:12 E5:4|C5:12 r:4|" + MOTIF_D + "|A5:12 F#5:4|D5:12 r:4")
PATROL_B = dict(chords="F|G|Am|C|F|G|E|E", two="twin", arp=[SPARK], bass=["R.RRR.RRR.RRR.a."], kit=[ROCK, DRIVE], fill=[BIGROLL, NONE], ins=dict(lead="brass", two="horn", arp="pluck"),
                lead="A5:6 G5:2 F5:4 A5:4|B5:6 A5:2 G5:4 B5:4|C6:6 B5:2 A5:4 E5:4|G5:12 E5:4|A5:4 C6:4 F6:6 E6:2|D6:6 B5:2 G5:4 D6:4|E6:8 B5:8|G#5:4 B5:4 E6:8")
PATROL = dict(speed=6, loop=1, ins=dict(lead="saw", two="stab", bass="growl"), sections=[
    dict(chords="C|C|C|C", pad="x---------------", arp=["1.3.4.3.1.3.4.3."], ins=dict(arp="sequence", two="horn"), two=["R---------------"], bass=[WALK], kit=["K.......K.......", "h...h...h...h..."], fill=[ROLL, NONE]),
    PATROL_A, PATROL_B, PATROL_A,
    dict(chords="Am|F|C|G|Am|F|G|G", two=["R-R-..R-R-..5-O-"], bass=[WALK], kit=["K..KS..K..K.S...", OFF], fill=[BIGROLL, NONE], ins=dict(lead="reed", two="stab", arp="glass"),
         counter="E4:16|F4:16|G4:16|D4:16|E4:16|F4:16|G4:8 A4:8|B4:16",
         lead="E5:2 A5:2 G5:2 E5:2 E5:2 A5:2 C6:2 A5:2|F5:2 A5:2 G5:2 F5:2 A5:8|G5:2 C6:2 B5:2 G5:2 G5:2 C6:2 E6:2 C6:2|D6:12 B5:4|"
              "E6:2 C6:2 B5:2 A5:2 E6:2 C6:2 A5:4|F6:2 C6:2 A5:2 F5:2 A5:8|G5:4 A5:4 B5:4 D6:4|G6:12 r:4"),
    PATROL_B])

# ---- Picket: Song 2. A riff that crawls down from E, over a bass that never sits on it
CRAWL = "E4:1 E4:1 D#4:1 D#4:1 D4:1 D4:1 C#4:1 C#4:1 E4:1 E4:1 D#4:1 D#4:1 E4:1 E4:1 D#4:1 D#4:1"
CREEP = "5.3.5.3.5.4.5.4."           # B G B G B A B A
PICKET_A = dict(chords="Em|Em|Em|Em|Em|Em|Em|Em", two=["R-------R-----R-"], bass=[CREEP], kit=[ROCK, EIGHTS], fill=[ROLL, NONE], ins=dict(arp="stab"),
                counter="|".join([CRAWL] * 8),
                lead="E5:2 F5:2 G5:2 F5:2 E5:2 F5:2 G5:2 F5:2|E5:2 E5:2 F5:2 F5:2 G5:2 G5:2 F5:2 G5:2|E5:2 F5:2 G5:2 F5:2 G5:2 G5:2 F5:2 F5:2|E5:12 r:4|"
                     "G5:2 A5:2 B5:2 A5:2 G5:2 A5:2 B5:2 A5:2|G5:2 G5:2 A5:2 A5:2 B5:2 B5:2 A5:2 B5:2|C6:4 B5:4 A5:4 G5:4|F#5:8 B5:8")
PICKET_B = dict(chords="C|D|Em|Em|Am|C|B|B", two="twin", arp=[RISE], bass=["R.RRR.RRR.RRR.a."], kit=["K.K.S..KK.K.S..K", DRIVE], fill=[BIGROLL, NONE], ins=dict(lead="brass", two="brass", arp="sequence"),
                lead="E5:4 G5:4 C6:8|D6:6 C6:2 A5:4 F#5:4|G5:4 B5:4 E6:8|D6:4 B5:4 G5:8|C6:6 B5:2 A5:4 C6:4|E6:6 D6:2 C6:4 G5:4|B5:8 D#6:8|F#6:8 D#6:4 B5:4")
PICKET = dict(speed=6, loop=1, ins=dict(lead="saw", two="saw", bass="growl"), sections=[
    dict(chords="Em|Em|Em|Em", pad="", two=["R---------------"], counter="|".join([CRAWL] * 4), ins=dict(arp="stab"), bass=[NONE, NONE, CREEP, CREEP], kit=[["K...............", "K...............", FOUR, FOUR], [NONE, NONE, EIGHTS, EIGHTS]], fill=[ROLL, NONE]),
    PICKET_A, PICKET_B, PICKET_A, PICKET_B,
    dict(chords="Em|C|Am|B|Em|C|Am|B", two=[CHUG], bass=["RRR.RRR.RRR.RRO."], kit=["K..KS..K..K.S...", OFF], fill=[BIGROLL, NONE], ins=dict(two="stab"),
         lead="B5:3 G5:3 E5:2 G5:4 B5:4|C6:3 G5:3 E5:2 G5:8|A5:3 C6:3 E6:2 C6:4 A5:4|B5:6 D#6:2 F#6:8|E6:3 B5:3 G5:2 B5:4 E6:4|G6:3 E6:3 C6:2 E6:8|C6:2 E6:2 A6:4 E6:4 C6:4|B5:4 D#6:4 F#6:8")])

# ---- Belt: Song 3. A walk up a chord, which comes back an octave up
BELT_T = "C5:2 E5:2 G5:2 G5:2 G5:2 A5:2 F#5:2 E5:2|D5:2 E5:2 D5:2 C5:10"
BELT_U = "D5:2 F#5:2 A5:2 A5:2 A5:2 B5:2 G#5:2 F#5:2|E5:2 F#5:2 E5:2 D5:10"
BELT_A = dict(chords="C|C|C|C|D|D|D|D", bass=["R.O.R.O.R.R.O.R.", "O.R.O.R.R.O.R.O."], kit=["K.S.K.SSK.K.S.K.", DRIVE], fill=[ROLL, NONE], two="echo", arp=[SPARK, SPIN], ins=dict(two="musicbox", arp="pluck"),
              lead=f"{BELT_T}|{BELT_T}|{BELT_U}|{BELT_U}")
BELT = dict(speed=6, loop=1, ins=dict(lead="reed", two="vibes", bass="synbass", pad="glass"), sections=[
    dict(chords="C|C|D|D", pad="x---------------", arp=[SPARK], two=["R---------------"], ins=dict(two="horn", arp="musicbox"), bass=["R.O.R.O.R.R.O.R."], kit=["K.......K...K...", "h.h.h.h.h.h.h.h."], fill=[ROLL, NONE]),
    BELT_A,
    dict(chords="Am|D|Am|D|F|G|Bb|Bb", two="twin", arp=[RISE], bass=["R.O.R.O.R.R.O.a."], kit=["K..KS...K.K.S...", OFF], fill=[BIGROLL, NONE], ins=dict(lead="horn", two="strings", arp="bell"),
         lead="E5:4 A5:4 C6:8|F#5:4 A5:4 D6:8|E6:6 D6:2 C6:4 A5:4|F#6:12 D6:4|C6:6 A5:2 F5:8|D6:6 B5:2 G5:8|F6:8 D6:4 Bb5:4|D6:4 F6:4 Bb6:8"),
    BELT_A,
    dict(chords="Em|Em|F|F|Em|Em|D|G", two=["R.R.O.R.5.R.O.R."], bass=["R-------R---R-O-"], kit=["K.......S.......", "h...h...h...o..."], fill=[BIGROLL, NONE], ins=dict(lead="flute", two="marimba", arp="vibes"),
         counter="G4:8 B4:8|E4:8 G4:8|A4:8 C5:8|F4:8 A4:8|G4:8 B4:8|E5:8 B4:8|A4:8 F#4:8|G4:8 B4:8",
         lead="B5:8 G5:4 E5:4|G5:4 B5:4 E6:8|C6:8 A5:4 F5:4|A5:4 C6:4 F6:8|E6:6 B5:2 G5:8|G5:4 B5:4 E6:8|F#6:6 D6:2 A5:8|B5:4 D6:4 G6:8")])

# ---- Boss: two notes that grind on each other, and steps that come nearer
GRIND = "|".join(["E4:2 D#4:2 E4:2 D#4:2 E4:2 D#4:2 E4:2 D#4:2"] * 4)
STEPS = "G#4:4 B3:4 A4:4 B3:4|B4:4 B3:4 A4:4 G#4:4"
BOSS_A = dict(chords="E|E|E|E", two=["R--R--R-R--R--R-"], pad="", counter=GRIND, bass=["RRR.RRR.RRR.RRR."], kit=[["K..K....S.....K.", "K..K..K.S...K.K."], "h.h.h.h.h.h.h.h."], fill=[BIGROLL, NONE],
              ins=dict(arp="stab"), lead=f"{STEPS}|{STEPS}")
BOSS = dict(speed=6, loop=0, ins=dict(lead="brass", two="growl", bass="growl", pad="strings"), sections=[
    BOSS_A,
    dict(BOSS_A, ins=dict(arp="saw"), lead="G#5:4 B4:4 A5:4 B4:4|B5:4 B4:4 A5:4 G#5:4|F#6:1 r:3 F#6:1 r:3 F#6:1 r:5 F#6:2|G#5:3 B4:3 A5:4 B4:2 G#5:4"),
    dict(chords="Am|E|F|E|Am|E|F|B", two="twin", arp=["1.1.3.1.4.1.3.1."], bass=["R.RRR.RRR.RRR.RR"], kit=["K.K.S.K.K.K.S.K.", DRIVE], fill=[BIGROLL, NONE], ins=dict(lead="saw", two="saw", arp="sequence"),
         lead="C6:6 B5:2 A5:4 E5:4|G#5:6 B5:2 E6:8|F6:6 E6:2 C6:4 A5:4|G#5:12 B5:4|C6:4 E6:4 A6:8|G#6:6 E6:2 B5:8|A5:4 C6:4 F6:8|D#6:8 F#6:8"),
    dict(chords="E|F|E|F", pad=STABS, two=[CHUG], bass=["RRRRRRRRRRRRRRRR"], kit=["K.K.K.K.K.K.S.SS", "h.h.h.h.h.h.o.o."], fill=[BIGROLL, NONE], ins=dict(two="stab"))])

# ---- The title: Song 1's tune at its ease, in a big room
TITLE_T = dict(chords="C|C|Am|F|D|D|Bm|G", two="echo", arp=[RISE], bass=["R...R.R...R.R.a."], kit=["K...S...K.K.S...", OFF], fill=[ROLL, NONE], ins=dict(two="glass", arp="pluck"),
               lead="C5:2 E5:2 D5:2 C5:2 C5:2 E5:2 G5:2 E5:2|G5:12 E5:4|C5:2 E5:2 D5:2 C5:2 C5:2 E5:2 A5:2 E5:2|A5:8 F5:8|"
                    "D5:2 F#5:2 E5:2 D5:2 D5:2 F#5:2 A5:2 F#5:2|A5:12 F#5:4|D5:2 F#5:2 E5:2 D5:2 D5:2 F#5:2 B5:2 F#5:2|B5:8 D6:8")
TITLE_H = dict(chords="C|G|Am|F|C|G|F|G", two="twin", arp=[SPARK], bass=["R.RRR.RRR.RRR.a."], kit=[ROCK, DRIVE], fill=[BIGROLL, NONE], ins=dict(lead="brass", two="brass", arp="sequence"),
               lead="E6:6 D6:2 C6:4 G5:4|D6:6 C6:2 B5:4 G5:4|C6:6 B5:2 A5:4 E5:4|A5:4 C6:4 F6:8|E6:6 D6:2 C6:4 E6:4|G6:6 F6:2 D6:4 B5:4|A5:4 C6:4 F6:6 E6:2|D6:12 r:4")
TITLE = dict(speed=7, loop=1, ins=dict(lead="saw", two="saw", bass="synbass", pad="strings"), sections=[
    dict(chords="C|C|Am|F", pad="x---------------", arp=["1.3.4.6.4.3.1.3."], ins=dict(arp="bell", two="horn"), two=["R---------------"], bass=["R---------------", "R-------R---R-a-"], kit=["K...............", "h...h...h...h..."], fill=[BIGROLL, NONE]),
    TITLE_T, TITLE_H,
    dict(chords="Am|F|C|G|Am|F|D|G", two="echo", arp=[SPIN], bass=["R-------R---5-a-"], kit=["K.......S.......", EIGHTS], fill=[ROLL, NONE], ins=dict(lead="reed", two="vibes", arp="musicbox"),
         lead="E5:4 A5:4 C6:8|C6:6 A5:2 F5:8|G5:4 C6:4 E6:8|D6:12 B5:4|C6:4 E6:4 A6:8|F6:6 C6:2 A5:8|F#5:4 A5:4 D6:8|B5:4 D6:4 G6:8"),
    TITLE_T, TITLE_H])

# ---- Once each
OVER = dict(speed=7, loop=0, ins=dict(lead="horn", two="horn", bass="growl"), sections=[
    dict(chords="Am|F|Dm|E|Am", lead="C6:6 B5:2 A5:8|A5:6 G5:2 F5:8|F5:4 E5:4 D5:8|E5:8 G#4:8|A4:16", two="twin", bass=["R-------R---5---", "R-------R---a---", "R---5---R-------", "R---R---R---R---", "R---------------"],
         kit=["K.......S.......", "h...h...h...h..."], fill=["K...............", "C..............."])])
CLEAR = dict(speed=6, loop=0, ins=dict(lead="brass", two="brass", bass="growl"), sections=[
    dict(chords="C|F|G|C", lead="C5:2 E5:2 D5:2 C5:2 C5:2 E5:2 G5:4|A5:4 C6:4 F6:8|D6:4 G6:4 B5:4 D6:4|C6:2 E6:2 G6:12", two="twin", arp=[SPARK], bass=["R.R.R.R.R.R.O.a."], kit=[ROCK, EIGHTS], fill=["K.K.K...........", "C..............."])])
VICTORY = dict(speed=6, loop=1, ins=dict(lead="brass", two="brass", bass="growl"), sections=[
    dict(chords="F|G|C|C", lead="F5:4 A5:4 C6:8|G5:4 B5:4 D6:8|E6:4 G6:12|G6:8 r:8", two="twin", arp=[SPARK], bass=["R.R.R.R.R.R.O.a."], kit=[FOUR, EIGHTS], fill=[BIGROLL, NONE]),
    dict(TITLE_H, bass=["R.RRO.RRR.RRO.a."]), dict(PATROL_B, lead=PATROL_B["lead"]), TITLE_H,
    dict(chords="C|C|Am|F|D|D|F|G", two="echo", arp=[SPIN], bass=[WALK], kit=[FOUR, DRIVE], fill=[ROLL, NONE], ins=dict(lead="saw", two="epiano", arp="musicbox"),
         lead=MOTIF_C + "|C6:2 E6:2 D6:2 C6:2 C6:2 E6:2 A5:4|A5:4 C6:4 F6:8|" + MOTIF_D + "|F6:6 E6:2 C6:8|D6:8 G6:8")])

SONGS = dict(Title=TITLE, Picket=PICKET, Patrol=PATROL, Belt=BELT, Boss=BOSS, Over=OVER, Clear=CLEAR, Victory=VICTORY)
