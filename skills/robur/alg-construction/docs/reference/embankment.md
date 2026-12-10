# Погруженная часть насыпи, срезка слоя, уступы

Первоисточники: [macroposthonia_peat_type_1.md](../docs_constructions/creation_individual_elements/macroposthonia_peat_type_1.md), [_type_2](../docs_constructions/creation_individual_elements/macroposthonia_peat_type_2.md), [_type_3](../docs_constructions/creation_individual_elements/macroposthonia_peat_type_3.md), [macroposthonia_sediment_mounds.md](../docs_constructions/creation_individual_elements/macroposthonia_sediment_mounds.md), [macroposthonia_cutoff_layer.md](../docs_constructions/creation_individual_elements/macroposthonia_cutoff_layer.md), [macroposthonia_ledge.md](../docs_constructions/creation_individual_elements/macroposthonia_ledge.md), [rifling_ledges.md](../docs_constructions/amendments_to_volume_work/rifling_ledges.md); исходники `Lib/road_immersed_fill*.py`, `draft_fill.py`, `layer_cutting*.py`, `road_ledge*.py`.

## Частичная выторфовка тип1 / Частичная выторфовка тип2 — `road_immersed_fill1,RoadImmersedFill1` / `road_immersed_fill2,RoadImmersedFill2`

- Общий базовый класс `RoadImmersedFill` (`Lib/road_immersed_fill.py`).
- Указание: **левая** точка подошвы, затем **правая**. Точки подошвы берутся на проектном поперечнике.
- Линия земли `Earth`, если не задана, при построении берётся `GetEgContour()`.

| Свойство | По умолч. | Смысл |
|---|---|---|
| `Earth` | чёрная земля | линия земли |
| `leftCatchPoint`, `rightCatchPoint` | — | левая / правая точка подошвы |
| `peatDepth` | 3.0 | глубина выторфовывания, м |
| `draft`, `draftWidth` | 0.5, 6.6 | осадка насыпи и ширина осадки, м |
| `peatWidth`, `offset` (только тип1) | 6.0, 0.0 | ширина выторфовывания; отступ от подошвы, м |
| `edgeDraft` (только тип2) | 0.19 | осадка по краям, м |

- Контуры выторфовки и осадки — код 2600 (насыпь); объём — 2571.
- Сообщения:
  - «Не найдено пересечения оси с землей»;
  - «Не найдено пересечения левой/правой подошвы с землей» (только тип1) — вертикаль через точку подошвы не пересекает `Earth`. Обычно чёрный поперечник короче насыпи.

## Частичная выторфовка тип3 — `road_immersed_fill3,RoadImmersedFill3`

- Самостоятельный класс. Указание: левая, затем правая точка подошвы.

| Свойство | По умолч. | Смысл |
|---|---|---|
| `Earth`, `leftCatchPoint`, `rightCatchPoint` | — | как у типа 1 |
| `offset` | 0.0 | отступ от подошвы, м |
| `peatDepth`, `peatSlope` | 3.0, 1.0 | глубина и заложение откосов выторфовывания |
| `draft`, `draftSlope` | 0.5, 1.0 | осадка и заложение откосов осадки |
| `inside` | True | откосы внутрь |

- Выходы: `peatContour`, `draftContour` (код 2600); объём 2571.
- Сообщения: как у типа 1, а также «Не найден левый узел выторфовки», «Не найден левый/правый узел осадки».

## Осадка насыпи — `draft_fill,DraftFill`

- Указание: левая, затем правая точка подошвы.
- Свойства: `leftCatchPoint`, `rightCatchPoint`; `draft` (0.5) — величина осадки, `draftWidth` (6.6) — ширина осадки, м.
- Выход: `draftContour` (код 2006); объём 2000.
- Сообщение «Не найдено пересечения оси с землей».

## Срезка слоя параллельно земле / с уклоном/откосом — `layer_cutting_parallel_to_eg,LayerCuttingParallelToEg` / `layer_cutting_with_inc,LayerCuttingWithInc`

- Общий базовый класс `LayerCutting` (`Lib/layer_cutting.py`). Указание: левая, затем правая точка подошвы (границы срезки на поперечнике земли).

| Свойство | По умолч. | Смысл |
|---|---|---|
| `leftCatchPoint`, `rightCatchPoint` | — | левая / правая граница |
| `depth` | 1.0 | глубина срезки, м |
| `slopesInc` | 1.5 | заложение откосов краёв срезки, 1:n |
| `leftLedge`, `rightLedge` | 0.0 | полка слева / справа — смещение начала срезки от подошвы, м |
| `inc` (только «с уклоном») | 40 | уклон низа срезки, ‰ |

- Контур срезки — код 2004; объём 2000.
- Сообщения:
  - «Не найдено пересечения левой/правой оси с землей» — вертикаль через границу не попадает на землю;
  - «Не найдено пересечения левого/правого откоса (срезки) и дна» — откос края не встречает дно срезки. Причины: большая полка или заложение при малой ширине срезки;
  - «Не найдено пересечения оси с землей» (только «с уклоном»).

## Срезка слоя в выемке — `layer_cutting_to_cut_slope,LayerCuttingToCutSlope`

- Указание: граница (контур) **слева**, затем **справа**, обычно откосы выемки.
- Свойства: `leftSlope`, `rightSlope` (`CrsContour`), `depth` (1.0) — глубина, м.
- Сообщения: «Не найдено пересечения с левым/правым откосом».

## Уступ вниз / Уступ вверх — `road_ledge,RoadLedge` / `road_ledge_to_top,RoadLedgeToTop`

- Нарезка уступов в контуре (например, при уширении насыпи по существующему откосу).
- Указание: **контур** нарезки уступа, затем **узел** начала уступа.
- Сторона определяется автоматически по геометрии контура, разворот — по уклону контура.

| Свойство | По умолч. (вниз / вверх) | Смысл |
|---|---|---|
| `catchContour`, `catchPoint` | — | контур нарезки, узел начала |
| `delta` | 0.0 | смещение уступа относительно точки вставки, м |
| `height` | 0.5 / 0.0 | высота ступени (вниз — задаёт уступ; вверх — максимум) |
| `width` | 0.0 / 2.0 | ширина полки (вниз — максимум; вверх — задаёт уступ) |
| `slope` | 0.0 | заложение откоса уступа, 1:n |
| `inc` | 0.0 | уклон полки, ‰ |
| `fill`, `semanticCode1` | False, 2600 | заполнять срез уступа, код заполнения |

- «Уступ вниз» строится по высоте, «Уступ вверх» по ширине полки.
- Выход: `LedgeContour` (код 2035); объём 2035.
- Сообщение «Не найдено пересечения с контуром уступа».
