<p align="center"><img src="brand/modconcepts-banner.svg" alt="ModConcepts" width="560"></p>

# Mates

Mates — a Eurorack-inspired instrument for the MPC and a love-letter to Mutable Instruments, built with Akai's MPC Plugin SDK (MPC OS 3.10.1 or later).

- MOSC: a macro oscillator built on Émilie Gillet's open-source code, playing custom builds made with Rubato Audio's Plaits Palette. Design a build in your browser or on your phone, save its configuration into Mates' Palette folder, and switch between builds instantly. The stock firmware includes a bank of models from Rings, alongside firmware features added by Rubato (e.g. such as ability to allocate the Aux to stereo or sub oscillator).
- FLTR: an analog multi-mode filter, modelled from its circuit and checked against a simulation of its schematic, with a function generator on the filter and a circuit-modelled VCA after it (AD, Hold or Drone).
- GRAIN: a granular processor based on Beads.
- ROUTING: a modulation matrix for the four function generators (FG's second page) and the Turing machine (TURING's second page); almost every parameter is a destination.
- FG: four function generators inspired by Make Noise Maths, each with its own destination.
- TURING: Marbles' random sequencer adapted for the MPC, playing up to three voices or modulating anything: a generative dream.
- LFO: eight phase-shifted LFO lanes (sine to square, spread apart), free or locked to the MPC's tempo, each sent anywhere.
- 48 factory presets, deep and Detroit-leaning: basslines, chord progressions, dub chords, drones and grooves.

Includes open-source DSP code by Émilie Gillet (Mutable Instruments), used under the MIT licence. Free and open source (MIT). Mates is an independent project, not affiliated with or endorsed by Mutable Instruments, Make Noise or Akai Professional. Rubato Audio have given Mates their OK: thank you for the support.

The source is at [github.com/ModConcepts/Mates](https://github.com/ModConcepts/Mates). Mates is free and open source, and stays that way. If it earns a place in your beats, you can support ModConcepts with a tip on **[Ko-fi](https://ko-fi.com/E2O82BZ5D8)**: it keeps the updates coming.

## What's new in 1.5.1

- **LFO is now called LFO-8**, after its eight lanes. Only the name on screen changes: sounds, presets and saved projects are the same.
- The MIDI out setup below is corrected: nothing needs turning on in the MPC's Preferences.

### Using Mates MIDI

On the track you want to play (a plugin, MIDI or CV track), set its MIDI input to **Mates MIDI**, then pick the channel from the table. Nothing needs changing in the MPC's Preferences.

| Source | Channel | Message |
|---|---|---|
| TURING t1 (Note mode) | 1 | Notes |
| TURING t2 (Note mode) | 2 | Notes |
| TURING t3 (Note mode) | 3 | Notes |
| LFO-8 lanes 1-8 | 1 | CC 20-27 |
| FG 1-4 | 1 | CC 28-31 |
| TURING X1-X3 | 1 | CC 32-34 |

If the Mates track itself listens to All inputs, Mates ignores its own notes coming back.

## What's new in 1.5.0

- **MIDI out to other tracks**: Mates opens a MIDI port, **Mates MIDI**, that any MPC track can take as its MIDI input (see **Using Mates MIDI** above). TURING's notes come out on channels 1-3 (t1, t2, t3, in Note mode), so it can play another synth, a MIDI track or a CV track; LFO lanes 1-8 come out as CC 20-27, FG 1-4 as CC 28-31 and Turing X1-X3 as CC 32-34, on channel 1.
- **SIGNS is now LFO**, with **SHAPE** (sine > triangle > saw > square) and **SPREAD** (lanes together, up to an eighth of a cycle apart) on Q-Link bank 1 beside RATE and DEPTH. The scope draws the lanes as they are, with a line showing where they are now. LANE and LANE AMT are small touch knobs under them.
- **MPE from the MPC Live III pads** (and any MPE controller): each note bends, presses and slides on its own. Turn MPE on from the new **EXPRESSION** page (press MOSC until its third page) or the MPC's MPE badge. **PRESS TO** and **SLIDE TO** (both Off to start) send pressure and slide to Timbre, Morph, Harmonics, Twist, LPG Colour, LPG Decay or the filter Cutoff, each with its own amount. **MPE SETTINGS** opens the zone, channel and bend-range page. Without MPE, poly and channel aftertouch and CC74 drive the same routing.
- **XY touch pad** on the EXPRESSION page: Timbre across, Morph up and down.
- **Live modulation rings**: an orange ring round every knob shows where the FGs, LFO, TURING and your pads are pushing it right now.
- **Header**: an MPE lamp and an output meter with a clip light on every page.
- **Moving pictures**: the drone shows a slow animation, and GRAIN's freeze animates.
- **Shapes follow SLOPE smoothly** on the FG page and on FLTR's FG A and VCA: the picture bends step by step from LOG (left) through linear (middle) to EXP (right), as the sound does.
- **LFO lane meters**: every destination card has a small meter of its lane.
- **Sounds tile and Track Edit icon** for the MPC browser.
- **Bigger touch targets** on buttons that had captions over them.
- **Fix**: a GRAIN setting could divide by zero in the delay and crash the plugin.

Projects saved with 1.3 open as they were: pressure and slide start Off, MPE starts off, and the LFO starts as sines an eighth of a cycle apart, as SIGNS was.

## What's new in 1.3.2

- **Gen1 MPCs** (Live, X, One, Force on MPC OS 3.10.1): Mates now comes in a 32-bit build too. Gen1 CPUs are slower, so on Gen1 every preset plays one voice with the filter in Eco; both can be raised on the MOSC and FLTR pages if your project has the headroom. Gen1 support is new and not yet tested on Gen1 hardware: reports are welcome. Nothing changes on Gen2.

## What's new in 1.3.1

- **One look across every page**: TURING's X slots (page 2), FG's routing (page 2) and SIGNS now sit on the same brushed-silver faceplates as TURING and FG. Only the look has changed: sound, parameters, presets and saved projects are as in 1.3.0.

## What's new in 1.3.0

- **SIGNS**, a new page after FG (from ModConcepts Friends): eight sine LFOs at one rate, each a step further round the cycle, free or locked to the MPC's tempo. Each lane goes to any Q-Link knob with its own amount; **RANDOM** deals new destinations to the first N lanes (LANES 1–8) and leaves the rest.
- **FG, redesigned**: each generator now has its destination (TO) and DEPTH on its own module, with CYCLE (loop) and RETRIG push buttons, and a LOG–EXP slope knob. While cycling, nine buttons lock it to the MPC: Free, /8, /4, /3, x1, x2, x3, x4, x8 (x1 is one cycle per beat).
- **VCA**: a circuit model of Yves Usson's discrete YuSynth VCA (clean at normal levels, a soft squash when driven), and a third shape, **Drone**: the VCA stays open and, with a Gate trig, the sound keeps going after you let go (voice 1 drones on C3 until you play).
- **A new look**: MOSC, FLTR and GRAIN are white Eurorack panels; TURING is one silver module; FG is silver, after a classic function generator. Less text on every page.
- **GRAIN** is laid out like the module: Time, Size, Shape and Pitch in a row, each with its random amount right under it.
- **48 new factory presets** in twelve categories (see Presets, below).
- **Model** skips the empty slots of a build with fewer than 32, and Live View is always on.
- **Fixes**: the Wavetable engine crashed the MPC on its first note, and changing the chord table could corrupt the sound of the engine playing. Both are fixed.

Projects saved with 1.1 open as they were. FG's old Clock knob setting moves to the nearest of the nine buttons.

## Presets

The presets are written for the build built into Mates and its Rings bank, so they sound the same on every MPC (with another build loaded, the Model slot may hold a different engine). Every one has TURING set up, so switching it to NOTE on a played preset gives a line in key. Echoes are GRAIN's delay locked to the MPC clock, so they need the transport running.

| Category | Presets |
| --- | --- |
| Bass | Detroit Sub, Rubber Fold, FM Thump, Rings Pluck |
| Bassline (TURING plays) | Acid Shadow, Deep Minimal, Reese Roll, Modal Thud, Electro Funk |
| Chords | Detroit Stab, Dub Techno, Warm Organ, Deep Rhodes |
| Progression (TURING plays) | Disastrous Peace, Tonnetz Drift, Dub Chords, Colour Chords, String Ensemble |
| Keys | Deep Rhodes Bell, Sympathetic Piano, Wood Mallet |
| Line (TURING plays) | Jupiter Lead, Modal Bells, Wavetable Steps, Inharmonic Pluck |
| Arp (TURING plays) | Detroit Arp, Quantized Strings, Terrain Pulse |
| Pad | Detroit Strings, Deep House Pad, Sidechain Saws, Formant Choir |
| Drone (VCA Drone) | Walking Chords, Tonnetz Cathedral, Sympathetic Field, Harmonic Swell, Wavetable Tide, Resonant Wind |
| Drums | Deep Kick, Clap Snare, Open Hat |
| Groove (TURING plays) | Hats & Ghosts, Tom Rhythm, Rim Shuffle, Noise Shaker |
| Texture | Space Echo Hit, Noise Riser, Particle Rain |

Presets marked TURING plays start their sequence when the MPC's transport runs; the pad you play sets the root. Walking Chords and Resonant Wind use TURING's MOD mode to walk the drone through the scale (with Coarse at +6, which keeps those steps in key).

## What's new in 1.1.0

- **A new look**: every page is a row of Eurorack-style modules, one Q-Link bank to a module or a block of one.
- **FLTR** is an analog multi-mode filter modelled from its circuit (BP2, BP4, LP2, LP4, HP2), with BYPASS / ECO / HQ. Key tracking is a knob from 0 to 100%. FG B is now a **VCA** after the filter (AD, or Hold while the note is held); the FM knob is gone, as FG A's depth does that job.
- **MOSC**: each knob says what it does on the current engine, right above it; the Palette **Build** list is on page 1, and Poly / Trig move to page 2.
- **TURING**: its OFF / NOTE / MOD switch is at the top right of every page (OFF by default), and Range steps through every octave from 1 to 10.
- **Pages**: FG's routing and TURING's X slots are each their key's second page.
- **Defaults**: every generator's rise starts at 0; FG A's depth starts halfway and the VCA's all the way.
- **Fix**: AUX's sub-oscillator now always goes through the low-pass gate (behind the drum, modal, string and Rings engines it used to drone on).

Projects saved with 1.0 open as they were: FG B's routing and the FM amount move onto FG A when it is free, the VCA starts open, and TURING keeps its range.

## Plaits Palette builds

[Plaits Palette](https://rubato.audio/plaits-palette/) by Rubato Audio builds custom firmware for the macro oscillator module, in your browser: which engine sits in each of the module's slots (24, or 32 in four banks), chord tables, the waves its wavetable engines read, and the options menu's starting settings. Mates plays those builds.

Make your builds at **[rubato.audio/plaits-palette](https://rubato.audio/plaits-palette/)**. Many thanks to Rubato Audio for Plaits Palette and for supporting Mates.

It cannot use the firmware WAV (or HEX) itself: that is compiled code for the module's chip. It reads the build's **configuration** instead, the `.plaits-palette.json` file Palette's **Save configuration** button writes. Mates has its own copy of every engine it knows and lays them out the way the configuration says.

- **The build built into Mates** is `design/data/builtin.plaits-palette.json`: the stock firmware (its 24 factory engines). A new Mates instance with no project starts on it. Every build, this one included, also has the Rings bank (M1–M6) after its own banks. The project's `palette/` folder is only for the install script.
- **Switching builds on the MPC, while it plays:** save the configuration from Palette into a folder named **Plaits Palette** at the top of any of the MPC's drives (an SD card, a USB stick or its internal drive). On MOSC's second page, press **Reload** (Mates looks on the drives again), then **Builds**, and tap the build to play it. Mates fades the oscillator out for about 25 ms, changes build, restrikes the notes you are holding and fades back in.
- **A project remembers its build** by name and file. When it loads, Mates plays that build again if it is on one of the drives; if not, it keeps the build it has and the Palette Build box says which one the project wanted.
- **Install on MPC.command** also copies `palette/` into the plugin's own `Palette` folder (listed as WITH MATES), replacing what was there, and checks for engines Mates does not have.
- **A slot whose engine Mates does not have** stays silent, and its picture says so. The Builds panel marks a build with any such slots as SOME SILENT, and its details say how many.

What a build sets, and what Mates does with it:

| In the configuration | In Mates |
| --- | --- |
| Slots (engine per slot) | The Model knob and the model picker, in banks of eight: Green, Red, Amber (and a fourth for 32-slot builds) |
| Chord tables (up to 16) | Chord Table, on MOSC's second page; Chords, String Machine, Chiptune, Supersaw Chords, Wave Paraphonic and Helix play it |
| Wave lines (Chords' 15 waves, the 33-wave line) | Chords' upper MORPH range and Wave Paraphonic read them (the factory banks; a custom wave bank is not supported and reads bank 1) |
| Stereo engines | In Stereo, these render their own left and right; every other engine plays OUT left and AUX right |
| Starting options | Mates' defaults match this build's: AUX in Stereo |

### The engines

Mates knows **all of the stock firmware's engines** (they are Émilie Gillet's code, with Palette's fourth control added where Palette adds one) and **these Palette engines**, which are **Mates' own versions, written from Palette's field guide**: CSaw, Sub Osc, Saw Comb, Wave Scan, Fold, Acid, Supersaw Chords, Wave Paraphonic, Helix, Vowel FOF, Ring Mod, Saw Square and Noise Bank. They do what the guide says each knob does and carry what it says on OUT and AUX, but they are not Palette's code and do not match it sample for sample. Acid is Dylan Bolink's design and Supersaw Chords Dirk Hoppmann's, both contributed to Palette; Helix is Rubato Labs'. The built-in build's chord tables include Jon Butler's Colour Chords, Joe McMullen's Disastrous Peace and Rubato Audio's Tonnetz Walk (MIT).

Palette names the stock engines with ids. This build uses eleven of them, and Mates knows those exactly; for the other stock engines (the FM, wavetable, speech, noise and drum engines) Mates expects the ids Palette most likely uses (`two-op-fm`, `six-op-fm-1`, `wavetable`, `speech`, `analog-bass-drum` and so on), so if the install script calls one of them unknown, its id needs adding to `src/palette/palette_config.cc`. Wave Scan reads Braids' own wavetables, and Vowel FOF the stock firmware's vowel formants.

**Mates' Rings bank.** After the build's banks, every build gets a fifth bank, **Rings** (M1-M6): Rings' six models (Modal, Sympathetic Strings, String, FM Voice, Quantized and String + Reverb) as engines, from Tings' copy of Rings. Harmonics is Rings' Structure (in Quantized, it also picks the chord), Timbre its Brightness, Morph its Damping and Twist its Position. Each note strums it with Rings' internal exciter, and Rings' own decay is the envelope (the low-pass gate stays open). OUT is the sum of Rings' two outputs and AUX their difference, so in Stereo its two pickups spread left and right. With two or four voices, each Rings uses fewer modes in the Modal model, as Rings does when it plays polyphonically (60 modes with one voice, 28 with two, 12 with four). Rings runs here at the macro oscillator's rate; Mates keeps it in tune, but its decays and reverb run about 8% faster than on the module. For Rings with an audio input and its own page, there is Tings.

Palette's other library engines (Rubato's and the community's: Glisson, GENDY, Pulsar, Natural Speech, Bytebeat and the rest) are not in Mates yet. A build that uses them plays everything else; those slots stay silent.

TWIST (Palette's fourth control) is on MOSC's first page. On the stock engines Mates adds it the way the guide describes, and at noon they sound as stock: Virtual Analog (square / saw balance), Phase Distortion (modulator ratio), Chords (voice-group balance), Modal Resonator (exciter resonance), Inharmonic String (excitation length), String Machine (ensemble), Wave Terrain (Y offset), VA + VCF (drive), Granular Formant (carrier bleed), Waveshaping (folder symmetry) and Particle Noise (diffusion). The other stock engines have no TWIST.

## Playing it

Polyphony is 1, 2 or 4 voices. Each voice is one macro-oscillator voice, with the module's own decay envelope and low-pass gate; a new note takes the free voice that has waited longest, or the oldest one when they are all busy. With two or four voices they are spread across the stereo field.

**TRIG** is Palette's trigger response, played by notes: **Trigger** pings the low-pass gate on each note (the module with TRIG patched); **Gate** holds it open while the note is held and lets it close after (LEVEL patched from a gate); **Vel Trig** and **Vel Gate** do the same with the pad's velocity setting the level and the accent.

Harmonics, Timbre, Morph and Twist are the engine's four controls (what each does on the current engine is written on the page). Coarse is a semitone transpose, ±36; Fine is ±100 cents. LPG Decay and LPG Colour are the module's DECAY and LPG COLOUR settings. **Env → Pitch / Timbre / Morph** are the module's three attenuverters: with nothing patched, they set how far the internal decay envelope moves the frequency, Timbre and Morph (centre is none, left inverts). Aux Mix fades from OUT to AUX; in Stereo it is not used, because OUT and AUX are then the left and right channels.

Palette's options menu is on MOSC's second page:

- **Aux Out** (light 1): Aux (the engine's AUX), Stereo (OUT left, AUX right) or Sub Osc (AUX replaced by the suboscillator).
- **Sub Osc** (light 2): square or sine, at the note or one or two octaves down.
- **Hold** (light 7): S&H takes Harmonics, Timbre, Morph and Twist when a note starts and keeps them for that note.
- **Attenuverters** (light 8): Stock is the module's. Drift moves Timbre and Morph continuously; Step picks a new held offset for each note. Either way the Env → Timbre and Env → Morph knobs set how far (and, in Drift, how fast); left of centre keeps most values close, now and then far, right of centre spreads them evenly. The envelope then no longer moves Timbre and Morph.
- **Chord Table**: the build's tables, by name.

The oscillator runs in the module's 12-sample blocks at the module's corrected 47872.34 Hz and is resampled to 44100, the only rate MPC OS runs. Everything after it runs at 44100.

Pitch bend is ±2 semitones. CC 120 and CC 123 release every note.

## Routing

The routing (FG's second page) has four banks, one routing slot each. A slot's destination is any Q-Link knob on any page (MOSC, its settings, FLTR, GRAIN, FG, TURING), picked from a panel; by default the slots go to Harmonics, Timbre, Morph and Twist. FG1–FG4 each reach a slot through their own depth, and the slot mixes what reaches it:

- **Sum** adds the generators.
- **Or** takes the highest and ignores negatives.
- **Inv** adds them and turns the result upside down.

The modulation is added to where that knob sits on its own page, and a full depth sweeps the whole knob; two slots on the same knob add up, and a knob a slot lets go of returns to where you left it. Pitch is the exception: it bends the oscillator up to four octaves either way, with a finer depth curve so small depths give small detunes. Model is a destination too, so a generator can walk through the models.

GRAIN and then Reverb sit at the end of the chain. Reverb is the reverb from Mutable Instruments Beads (MIT), played the way Beads plays its single REVERB knob: hard left is dry, and turning it up raises the amount and lengthens the decay together.

Each generator is an AD function. Attack and decay are the time a full rise or fall takes, from 4 ms to 8 s, and that time stays put while slope changes. Slope bends the curve the same way whether or not the generator is looping: full left is logarithmic and leaves the bottom quickly, the centre is linear, and full right is exponential and creeps before it snaps. The readout says Log, Linear or Exp at those three places. A note turns the voltage around only while it is falling, from wherever it is, so a long rise divides notes the way Maths divides a clock.

Loop runs the fall straight back into the rise and swings the voltage around zero, so it behaves as an LFO. It does not change the slope. With the slope centred and attack equal to decay, that wave is a triangle. Both knobs at the centre is about 3 Hz. A shorter attack than decay leans the wave into a ramp.

Clock is nine buttons, shown while the generator cycles: Free, then /8, /4, /3, x1, x2, x3, x4 and x8 of the MPC's beat (x1 is one cycle per beat, /4 one per bar). A clocked generator keeps its rise and fall shape and locks the whole cycle to that ratio; with no clock it follows the last tempo, or 120. A one-shot generator is always free: a note starts the rise. RETRIG restarts a cycling generator on every note.


## The MPC screen

Six function keys: MOSC, FLTR and GRAIN in signal order, then TURING, FG and SIGNS; MOSC, TURING and FG have a second page (press the key again; the two dots at the top say which page you are on): MOSC's settings, TURING's X slots and FG's routing. Every page is a row of modules. TURING's OFF / NOTE / MOD switch is at the top right of every page. Every page is built from blocks of four, and each block is one Q-Link bank, so on a four-knob MPC (Live III, Live II, One) the Q-Link button steps through the blocks and the MPC frames the one under your hand. Touching a control on screen jumps the Q-Links to its bank. Double-tap a knob for the large editor. Stepped settings (poly, trig, the options, mix, loop) are touch buttons.

**MOSC**, the oscillator. The module's column of eight lights with the slot lit in its bank's colour, the engine's name and what it is, and its OUT (bright) and AUX (blue) waveforms at the current Timbre and Morph, drawn from Mates' own engines. Under the names of Harmonics, Timbre, Morph and Twist, the page says what each does on this engine, and the right of the display says what AUX carries. The bank row has a button for each of the build's banks and the Rings bank, the playing one lit: tap one to play that bank's first slot. **ALL 40 SLOTS** (or a tap on the slot display) opens the model picker, the build's slots in a column per bank (tap a slot to play it, DONE to close). The page takes the bank's colour. The Model knob's readout names the slot and engine (G1 Virtual Analog). Banks, as rows:

| Bank | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| 1 | Model | Harmonics | Timbre | Morph |
| 2 | Twist | Coarse | Grain D/W | Reverb |

Grain D/W is the same control as DRY/WET on the GRAIN page. It starts at zero (fully dry); it is heard while GRAIN is switched on.

**Build**, beside Macro Osc: the build playing (its slots and chord tables) and a list of the builds on the MPC's drives, up to eight, newest first after the built-in one, the one playing lit; tap one to play it. **Reload** looks on the drives again. With no builds found, it says how to send one.

**MOSC, second page** (press MOSC again): the low-pass gate drawn large, the envelope amounts, the voice (Poly and Trig) and Palette's options. Banks, as rows:

| Bank | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| 1 | LPG Decay | LPG Colour | Aux Mix | Level |
| 2 | Env → Pitch | Env → Timbre | Env → Morph | Fine |
| 3 | Chord Table | | | |

**FG**, the four function generators side by side, one bank each: Rise, Fall, Slope (LOG–EXP) and Depth. Each shows its shape, CYCLE and RETRIG buttons, its destination (TO: tap it for the picker), its EOR / EOC lights and, while it cycles, its nine Clock buttons.

**SIGNS**, eight sine LFOs. One bank: Rate (0.01–20 Hz free; locked to the MPC it runs a power-of-two number of beats), Depth (all lanes), Lane (which lane the next knob sets) and Lane Amt. Each lane starts an eighth of a cycle after the one before. Tap a lane's card to pick its destination from every Q-Link knob. RANDOM deals new destinations to the first N lanes (LANES 1–8); the others keep theirs and stay out of the deal, so no two lanes share a destination. Model, Coarse, Level, Fine, the filter's Mix and VCA Depth are never dealt.

**FG page 2, the routing** (press FG again): four banks, one routing slot each: the depth of FG1, FG2, FG3 and FG4 into the bank's destination, and how they mix (Inv / Or / Sum). Each bank's destination is the big box at its top: tap it to open that bank's picker, a panel of every Q-Link knob on every page grouped by page (MOSC, SET for MOSC's second page, FLTR, GRAIN, FG and TURING), with the current pick lit and small numbers marking which banks send where. Tap a destination to send the bank there, OFF to clear it, and DONE to close. The routing's own depth knobs are not in the list. (How the modulation lands is under Routing, above.)

**TURING page 2, the X slots** (press TURING again): four slots (A–D) that send TURING's X outputs to the same destinations. Each slot has a source (X1, X2 or X3), a destination box with the same picker (letters mark which slots send where), a depth on Q1–Q4, and a shape: STEPPED holds each value until its output steps, SMOOTH glides between them. The meter shows the source now (with Live View on). A Turing X slot adds to whatever FG1–FG4 send to the same destination. X1 steps with t1, X2 with t2 (every clock) and X3 with t3; across the X Range, the slot's full depth sweeps the whole knob (MOSC Pitch: the finer pitch curve, as for the FG banks). The slots move while TURING is NOTE or MOD.

**Notes** (the orange button at the top of a slot's picker) makes that slot's output play MOSC instead: each trigger of its t strikes a note at its X's pitch above the root, as in NOTE mode, and the slot's depth and shape are not used. It works in both modes, so MOD with one slot on Notes is a Note + Mod set-up: say X1 plays the notes while X2 and X3 move the filter and the grains. In NOTE mode a Notes slot adds its output to those Polyphony plays. While any output plays notes, keys and pads set the root.

**TURING**, Marbles' random engine playing Mates, for generative, Turing-machine-style sequences. It is Marbles' own t and X generators and quantiser, with all three trigger outputs (t1, t2, t3) and all three CV outputs (X1, X2, X3; X1 steps with t1, X2 with t2, X3 with t3). The OFF / NOTE / MOD switch at the top right of every page sets its mode (OFF in a new project):

- **OFF**: keys and pads play as usual.
- **NOTE**: TURING plays the notes, and a key or pad you play sets the root it plays above instead of sounding. How many outputs play follows Polyphony: Poly 1, t1 at X1's pitch; Poly 2, t1/X1 and t2/X2, each its own voice; Poly 4, t1/X1, t2/X2 and t3/X3 (the fourth voice lets a released note ring on). As on the module, t2 is the master clock, so it fires on every step; in Coin mode t1 and t3 share the steps between them. The outputs that are not playing still reach TURING's X slots (its second page). The legend above the sequence says which output plays which voice.
- **MOD**: X1–X3 move TURING's X slots (its second page), and only an output a slot sends to **Notes** plays (none, by default: then keys and pads play as usual).

The controls:

- **t** (triggers): Rate, Bias (how often a step fires), Jitter, and Gate (note length, which matters for the Bow exciter); trigger modes Coin, Clusters, Drums, Divide, 3 States and Markov; range ÷4 / ×1 / ×4. The clock is Marbles' own, or eighth notes from the MPC's transport, which Rate then divides or multiplies.
- **X** (pitch): Spread, Bias and Steps (smooth to quantised), Range (1 to 10 octaves: up to 5 it spans the octaves above the root, past that it reaches below it too; 2, 5 and 10 are Marbles' +2 V, +5 V and ±5 V), and Marbles' six scales.
- **Déjà vu**: the amount (random at the left, a locked loop at noon, the loop shuffled to the right) and the loop Length, with LOCK t and LOCK X choosing which section loops, like Marbles' two déjà vu buttons.

The sequence picture is a ring of the last 16 steps: marbles are pitches (X1 blue, X2 teal, X3 violet), the blocks in the t1 (orange), t2 (yellow) and t3 (pink) rows are steps that fired, and the purple band is the déjà vu loop. Banks, as rows:

| Bank | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| 1 | Rate | t Bias | Jitter | Gate |
| 2 | Spread | X Bias | Steps | Range |
| 3 | Déjà vu | Length | | |

**FLTR**, a 4-pole analog multi-mode filter after the oscillator, modelled from its circuit (the netlist read from Émilie Gillet's published open-hardware PCB files). Its four poles are V2164 VCA cells into integrators; the resonance runs through an LM13700 OTA that the input goes through too, so the bass stays at any resonance and the OTA's saturation sets how it self-oscillates; the input gain stage clips softly on zeners, and the LP output passes through a second OTA VCA. The model is checked against a transistor- and op-amp-level simulation of that netlist (`tools/ripples_reference/`). The output chain is MOSC → FLTR → VCA → GRAIN → Reverb → out. It starts on, wide open (Freq at the top, Res and Drive at zero, Mix full), so it is clean until you turn it down.

- **BYPASS / ECO / HQ**: HQ runs the circuit at 4x the sample rate (31 samples of latency), ECO at 2x (15 samples, about a third of the CPU); Mix's dry signal is delayed to match.

- **Modes**: BP2 and BP4 (band-pass), LP2 and LP4 (low-pass, 12 and 24 dB/oct) and HP2 (high-pass): the circuit's three outputs with its 2-pole / 4-pole switch.
- **Freq** (20 Hz to 20 kHz), **Res** (the circuit's resonance: it self-oscillates from about three quarters up), **Drive** (the circuit's input gain, +0 to +20 dB into its zener soft clipping; the output is scaled back so it does not get louder) and **Mix**. **Key Track** is a knob from 0 to 100%: how far the cutoff follows the notes.
- **FG A** is the filter's own function generator (Rise, Fall, Slope, Depth), fired by every note, TURING's included, or free-running with LOOP. It goes to the cutoff (FREQ), the resonance (RES), the drive (DRIVE) or the mix (MIX).
- **VCA** (FG B) shapes the level after the filter, one for all voices. It is a circuit model of Yves Usson's discrete YuSynth VCA: clean at normal levels, an odd-harmonic squash when driven hard, and a soft turn-on at the bottom of its envelope. AD runs rise then fall on each note; HOLD stays up while a note is held, then falls; DRONE stays open. With DRONE and a Gate trig the low-pass gate stays open after the key goes up too: voice 1 drones from the start (C3 until you play a note) and every voice keeps its last note, while the Trig modes still ping over the open VCA. Depth at full right is a full envelope, 0 leaves the VCA open, and left of 0 ducks the sound on each note. LOOP turns it into a tremolo.

Three modules: Filter, FG A and VCA. Banks, as rows:

| Bank | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| 1 | Freq | Res | Drive | Mix |
| 2 | FG A Rise | FG A Fall | FG A Slope | FG A Depth |
| 3 | VCA Rise | VCA Fall | VCA Slope | VCA Depth |

**GRAIN**, Mutable Instruments Beads' granular processor, after the filter and before the reverb. It is Beads' own code: its grain engine, its four quality modes and its delay mode, without its reverb, because GRAIN feeds Mates' Beads reverb instead (GRAIN's REVERB knob is the same control as MOSC's). A new instance starts with it on, as Beads' delay (SIZE fully clockwise) with SEED on NOTE: in delay mode Beads takes its delay time from the seed, so the echoes follow the time between the notes you play (MPC CLOCK locks them to the MPC's eighth notes instead), and DENSITY picks a multiple or division of that time. BYPASS / ON switches GRAIN off or on. FREEZE stops recording, so the grains keep reading the audio already in the buffer.

- **Grains**: TIME (how far back in the buffer the grains read), SIZE (grain length; below a third the grains play backwards, and fully clockwise turns GRAIN into Beads' delay), SHAPE (Square, Decay, Bell, Reverse) and PITCH (±2 octaves, with flat spots at the unison, 1, 3, 4, 7, 12 and 24 semitones, as on the module).
- **Random**: Beads' four amount knobs. Right of noon every grain takes a random value around the knob above; left of noon only some grains do.
- **Mix**: DENSITY (left of noon, evenly spaced grains, faster further left; noon, one grain per seed; right of noon, random grains, more further right), FEEDBACK, DRY/WET and REVERB.
- **Seed**, what fires the grains: NOTE (while a note is held, TURING's included), MPC CLOCK (the MPC's eighth notes, as Beads' clocked mode: left of noon DENSITY divides the clock, right of noon it skips steps at random), or LATCHED (all the time, as with Beads' SEED button latched).
- **Quality**, as on the module: Hi-Fi (16-bit, 4.4 s of buffer), Lo-Fi (12-bit, 5.8 s), Clean Tape (12-bit at half rate, 11.6 s) and Dirty Tape (8-bit μ-law at half rate with wow and flutter, 17.4 s).

Each random knob sits under the knob it scatters. With SIZE fully up and SEED on MPC CLOCK, GRAIN is a tempo-locked tape echo: DENSITY picks an eighth (0.45) or a sixteenth (0.325) and TIME a whole multiple of it (1 at 0, 2 at 0.07, 3 at 0.14), so 0.325 and 0.14 give a dotted eighth. Banks, as rows:

| Bank | 1 | 2 | 3 | 4 |
| --- | --- | --- | --- | --- |
| 1 | Time | Size | Shape | Pitch |
| 2 | Time ± | Size ± | Shape ± | Pitch ± |
| 3 | Density | Feedback | Dry/Wet | Reverb |

The playheads, the EOR / EOC lights and the mix markers move with the generators, at most ten times a second.

In Program Q-Link mode the sixteen knobs are Model, Harmonics, Timbre, Morph, Twist, Coarse, Grain D/W, Reverb, then FG1–FG4 Rise and FG1–FG4 Fall.

## Build

Akai's MPC Plugin SDK sits outside this repo (`MPC_SDK`, default `~/Documents/mpc-plugin-builder-sdk-main`). The skin needs Python 3 with Pillow and numpy (`pip3 install pillow numpy`). Mates is MPC-only.

```sh
./build.sh            # the MPC plugin: build/ModConcepts - VST - Mates (arm32 and arm64)
./build.sh skin       # only the parameters and the skin, then previews in build/previews/
./build.sh preview model=8 timbre=0.6   # previews at any setting
./build.sh test       # Akai's host simulator at block sizes 32, 128 and 512
```

The skin is drawn by `design/build_skin.py` (artwork in `design/skin_art.py` and `design/mosc2_art.py`, Fira Sans in `design/fonts`, SIL Open Font Licence) into `skins/`, which the SDK copies into the plugin folder. Every picture is a film strip; the ones that depend on several knobs or on the build follow display-only parameters that `Mates.cpp` writes, and their frame layouts are shared with `mates_core.h` and with the engine order in `src/palette/palette_config.h`. MOSC's waveforms come from `design/data/mosc2_waves.npy`: every engine Mates knows at 3 timbre × 3 morph settings, rendered from Mates' own engines by `design/tools/render_waves.cpp` (run it again after changing an engine, and add a row to `mosc2_art.ENGINES` for a new one).

`./build.sh` has to end with `0 errors`, and each run of `./build.sh test` with `Result: PASS`.

The sound is in `src/mates_core.h` and `src/palette/` (the build's reader, `palette_config.cc`; the voice that hosts the slots, `palette_voice.cc`; Mates' versions of Palette's engines, `palette_engines.cc`); `src/Mates.cpp` wraps it for the MPC. The SDK compiles only the `.cpp` files directly in `src/`, so `Mates.cpp` includes the vendored Marbles and Beads sources itself, and each oscillator and Palette source has a small file of its own (`src/plaits_*.cpp`, `src/palette_*.cpp`). FLTR is `src/ripples_circuit.h`; GRAIN and TURING are Tings' own files (`src/tings_grain.h`, `src/tings_marbles.h`), shared unchanged.

The builds are found and read on a thread of each instance's own (`src/palette/palette_library.cc`), never on the audio thread; the core switches between them with a short fade (`offer_config` in `mates_core.h`), and the Palette Build box's words are the plugin's text for its display values (`formatPalette` in `Mates.cpp`).

The parameters are generated from `gen_params.py`, which also builds `palette/`'s configuration into the plugin (`src/palette/palette_default.h`). Change them there, then run the build. `vst/params.lock` records the order the device has already seen, so a later build will not quietly renumber a control. Saved projects find a control by its key and its position, so add new ones at the end and never rename or reorder. A project remembers the slot number, not the engine: with a different build, slot G1 plays whatever that build put there.

## Onto the MPC

Switch on **Enable Enhancements** and **External Plugin Support** under Preferences → Enhancements (Beta). Then use **Install on MPC.command** in this folder (developer mode, the SDK's `mpc_remote.py`); it adds the Palette configuration as well. Or copy the folder `build/ModConcepts - VST - Mates` into a folder named `VST2 Plugins` at the top of a drive, with a `Palette` folder inside it holding your `.plaits-palette.json`, and restart the MPC.

## Thanks

Mates stands on open-source work. The macro oscillator, Wave Scan's waves, GRAIN, the reverb and TURING's random engine are built on Émilie Gillet's open-source Mutable Instruments code, released under the MIT licence, and FLTR is modelled from one of her published open-hardware circuits (CC-BY-SA 3.0; no design files are included). The builds come from [Plaits Palette](https://rubato.audio/plaits-palette/) by Rubato Audio: thank you to Rubato Audio for making it and for supporting Mates, and for their OK to read Palette's builds. Mates reads Palette's configuration files and follows its field guide, and uses none of its code. The licences and sources are in `VENDORED.md` and at the top of each file. Mates is an independent project, not affiliated with or endorsed by Mutable Instruments.

## ModConcepts

The logo is a patch lead: a plug, its cable underlining the name, and a plug at the far end; the icon is MC on the same lead. The files are in `brand/` (`python3 brand/make_brand.py` draws them again): the logo for dark and light backgrounds, the banner above, the MC icon (dark and light), and the small version the plugin's pages show in their header. The wordmark is Fira Sans (SIL Open Font License, `design/fonts/OFL.txt`).

Mates is an independent project, not affiliated with or endorsed by Mutable Instruments, Émilie Gillet or Akai Professional / inMusic. Mutable Instruments is a registered trademark.
