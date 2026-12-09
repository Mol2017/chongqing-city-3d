# Guotai Arts Center (重庆国泰艺术中心) — plan

## Idea
The building is a stack of interlocking square tubes ("ticou"): red tubes run north-south, black tubes
east-west, one direction per layer, layers lying directly on each other like a log pile. The tube ends
stop at different lengths and the pile widens upward (dougong / bonfire). Everything else is secondary.

## Massing (L1)
- Mapped zone `main` kept; height revised from the 26 m default to 38 m / 7 storeys (estimate: theatre on
  floors 2-4 plus art museum above; no published height found — low confidence).
- Envelope: `envelope_inset(t)` steps 11 / 7.5 / 4 / 0.5 m in from the footprint at 20 / 45 / 70 % of the
  height: the pile is narrow at the plaza and reaches the mapped outline at the top, in dougong-like tiers.
- Three stacked glass core zones (`core_low`, `core_mid`, `core_top`) follow that envelope 2.5 m behind
  the tubes; they are the dark background seen between the bars.

## Facade system (L3)
- `add_bar_stack`: for every layer (1.4 m), parallel lines every 3.0 m across the plan; each line is
  clipped to the layer's envelope polygon and becomes one tube whose two ends are pushed out or pulled
  in by a deterministic stagger (-2.5 .. +4.5 m, occasionally +4 m more above 40 % height). Even layers red along
  the grid's "north" axis, odd layers black along its "east" axis. Some lines are left out for porosity.
- Square tubes have a folded rim, internal return and darker panel recessed behind the lip.
- Lobby glass with mullions below the first layer (3.0 m).
- The upper four layers span the roof outside a central court. A lower service deck, paving and louvred monitors are visible through the roof opening. The proportions follow the [architect’s aerial photograph](https://cuikaistudio.cadg.com.cn/pro/177/).

## Elements (L4)
- Double glass entrance door (two revolute joints) on the longest south-facing wall of the lobby core
  (which side the main entrance is on is not verified).

## Palette
red tubes #d02b1d, red mouths #8e1f17, black tubes #34363a, black mouths #17181a,
glass #33424d, mullions #5b6064, door glass #4a6475, roof deck #4a4c4e.

## Parts
core_glass (root), roof_deck, lobby_mullions, bars_red, bars_black, bar_ends_red, bar_ends_black,
door_main_left, door_main_right, court_paving, roof_monitors, roof_louvers.

## Budget
The compiled landmark contains 35,484 triangles.

## Critique log
1. Round 1: top layer was a solid black lid; outline a smooth bowl; red too weak. -> stepped envelope,
   wider stagger with bursts, sparse top layers ending on a red layer, brighter red / greyer black.
2. Round 2: full-length red tubes striped the whole roof. -> top layers cut to end stubs over a roof deck.
