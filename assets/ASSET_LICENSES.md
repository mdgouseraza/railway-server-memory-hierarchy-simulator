# Asset Licences — COA PBL Hero Assets

## Train consist (web/models/*.glb)

| File | Model | Source | Licence | Notes |
|---|---|---|---|---|
| `wap7.glb` | IR WAP-7/WAG-9 electric locomotive, IR blue livery | factory.railisland.com model `proc-vehicle-ir-wap7`; generator source `generator/inWap7.ts` | CC0 (site) / MIT (github.com/rail-island/rail-island-factory) | 20.6 m, 6 axles/2 bogies, dual cab, pantograph. Procedural model — not photoreal. |
| `lhb.glb` | IR LHB coach, Shatabdi livery, AC 3-tier | `proc-vehicle-ir-lhb-coach`; `generator/inLhbCoach.ts` | CC0 / MIT | 24.0 m, 4 axles/2 bogies. |
| `icf.glb` | IR ICF coach, IR blue, Sleeper class | `proc-vehicle-ir-icf-coach`; `generator/inIcfCoach.ts` | CC0 / MIT | 22.3 m, 4 axles/2 bogies. Alternative kept for variety. |

Generated locally via `designGlb()` from the MIT-licensed generator
(cloned to a scratch dir, not vendored). Download date: 2025-12-10.

## Textures (web/models/tex/)

| File | Asset | Source | Licence |
|---|---|---|---|
| `grass.jpg`, `grass_rough.jpg` | `aerial_grass_rock` 1kDiffuse/Rough | polyhaven.com | CC0 |

## Original Blender assets (fallback)

`assets/blender/build_train.py` → `web/models/train.glb`,
`assets/blender/train.blend` — 100% original procedural geometry,
no external assets, no licence obligations.
