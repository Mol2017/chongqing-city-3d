# Xinhua Road cableway station (长江索道新华路站) — plan

## Massing (L1/L2)
- `main`: the mapped 34.8 x 44 m rectangle, revised from the default 32.4 m / 10 storeys to 24.6 m / 6 storeys.
  Floors at 4.5, 8.52, 12.54, 16.56, 20.58 m.
- The site falls about 8 m from the Xinhua Road side (WNW) to the river side (ESE); z = 0 is the low side.
- `core` (added in code): lift / stair overrun 8 x 6 m on the roof, 3.4 m high, near the street side.

## Cable hall (the one boolean)
The cableway path ends at (5.3, -2.1) in this frame and leaves along (0.8775, -0.4795) through the ESE wall.
A hall 19.2 m wide and 9.9 m high is cut out of the block from 3 m behind the path end to the wall, floor at
the L4 floor (12.54 m), with two 3.3 m wide, 1.2 m deep cabin pits under the two tracks (u = +-3.6 m).
These numbers are shared with `buildings/yangtze_cableway`, whose frames, ropes and cabins stand in this hall;
this building does not model them.

## Facade (L3)
- Three plain sides: ribbon windows per storey, floor bands, pilasters every 5.8 m.
- River front: full-width ribbons on L1-L3 under the hall, short ribbons on the flanks beside it, a raised
  concrete surround around the hall mouth, dark lining inside the hall, guard rails at the platform ends.

## Elements (L4)
- Parapet 1 m, red roof sign board over the hall (16 x 2.2 m) and a smaller one on the street side.
- Street entrance on the uphill wall at the L3 floor (8.52 m): shopfront, canopy, landing, two door leaves.

## Joints
`door_street_left_swing`, `door_street_right_swing`: revolute about the vertical hinge, 0 - 90 degrees outwards.

## Palette
wall `#d8d3c6`, trim `#b9b4a8`, glass `#3d5566`, hall lining `#77736b`, sign red `#b8322a`,
steel `#8a8f94`, doors `#51606b`, paving `#9d9a92`.

## 站台细节
沿停靠槽设置连续扶手和止步线，中央站台在车门对应处留出上落客开口。座椅布置在两侧，顶灯照向站台，江侧屋顶牌和大厅站名牌使用模型空间题字。
