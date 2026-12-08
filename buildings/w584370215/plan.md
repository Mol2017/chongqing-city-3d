# Shangxin Street cableway station (长江索道上新街站) — plan

## Massing (L1/L2)
- `main`: the mapped 751 m2 polygon (about 29 x 27 m with a notch on the ESE side), revised from the default
  60.3 m / 19 storeys to 34.5 m / 9 storeys. Floors at 4.5 m then every 3.75 m.
- The site rises 6 - 7 m from the river side (WNW) to the Shangxin Street side (ESE); z = 0 is the low side.
- `core` (added in code): lift overrun 7 x 5 m on the roof, 3.4 m high.

## Cable hall (the one boolean)
The cableway path ends at (-2.65, -1.19) in this frame; the ropes leave along (-0.8775, 0.4795) through the
WNW wall. A hall 19.2 m wide and 9.9 m high is cut out of the top of the block from 3 m behind the path end to
the wall, floor at the L7 floor (23.25 m), with two 3.3 m wide, 1.2 m deep cabin pits under the two tracks.
These numbers are shared with `buildings/yangtze_cableway`, whose frames, ropes and cabins stand in this hall;
this building does not model them. With the Xinhua Road platform at +12.54 m the two platforms are 46.9 m
apart in height (published vertical interval: 47 m).

## Facade (L3)
Exposed concrete frame: columns every 4.2 m and 0.7 m floor beams in a lighter tone, ribbon glazing between
them. River front: frame and glazing on L1-L6 under the hall, a narrow glazed flank beside it, a raised
surround around the hall mouth, dark lining inside the hall, guard rails at the platform ends.

## Elements (L4)
- Parapet 1 m, red roof sign board over the hall (14 x 2.2 m).
- Street entrance on the uphill wall at the L3 floor (8.25 m): shopfront, canopy with a red fascia, landing,
  two door leaves.

## Joints
`door_street_left_swing`, `door_street_right_swing`: revolute about the vertical hinge, 0 - 90 degrees outwards.

## Palette
infill wall `#c2beb3`, frame `#d9d5ca`, glass `#3b5261`, hall lining `#77736b`, sign red `#b8322a`,
steel `#8a8f94`, doors `#51606b`, paving `#9d9a92`.

## 站台细节
沿停靠槽设置连续扶手和止步线，中央站台在车门对应处留出上落客开口。座椅布置在两侧，顶灯照向站台，江侧屋顶牌和大厅站名牌使用模型空间题字。
