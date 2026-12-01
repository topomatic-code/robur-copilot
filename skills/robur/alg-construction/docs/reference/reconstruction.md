# Реконструкция

Первоисточники: [reconstruction_existing_coating.md](../docs_constructions/creation_individual_elements/reconstruction_existing_coating.md), [alignment_coverage_by_types.md](../docs_constructions/creation_individual_elements/alignment_coverage_by_types.md), [reconstruction.md](../docs_constructions/total/reconstruction.md), [amendment_reconstruction.md](../docs_constructions/amendments_to_volume_work/amendment_reconstruction.md); исходники `Lib/broadening_construction.py`, `Lib/topup_construction.py`, `Lib/reconstruction_construction.py` (общий класс `ReconstructConsturction`), `Lib/renew_construction.py`.

Общее: элементы ставятся **ниже** слоёв дорожной одежды, которые модифицируют.

## Реконструкция существующего покрытия — `broadening_construction,BroadeningConstruction`

- Модифицирует контуры проектной дорожной одежды при использовании существующего покрытия. Параметры по участкам — «Поперечник → Поправки → Реконструкция…».
- Методы задаются раздельно по сторонам: Уширение, Ровик, Досыпка, Досыпка одним слоем, Не использовать. Подрубка уменьшает используемую ширину существующего покрытия и учитывается только при Уширении и Ровике. Граница выбирается по существующим или проектным кромкам. Стандартным схемам нужны коды точек чёрного поперечника: существующая ось — 5, кромка — 4. ([reconstruction.md](../docs_constructions/total/reconstruction.md))
- При вставке узлы подхватываются по кодам: ось — 257, левая кромка — 260, правая — 261; если их нет — запросы «проектная ось → левая кромка → правая кромка».
- Свойства: `center`, `leftEdge`, `rightEdge` — `CrsNode`; «Включить срезку обочины» (`disableSideCutting`, Да/Нет).
- Значения на поперечнике — переменные `RECONSTRUCTION_CORRECTION_*` (граница, тип, подрубка, мин. ширина ровика, уширение ровика). Пример подрубки в `Default_2_5_Category_4.act`: `UNDERCUT` слева прибавляется к X существующей кромки, справа вычитается, с ограничением проектной кромкой и осью.
- **Не установлено**: числовые коды `TYPE`/`BORDER`, смысл значения −1 (прочитано опытом у `RECONSTRUCTION_CORRECTION_BORDER*`), пользовательская `BORDER_VALUE`, точные правила `MIN_TRENCH`/`EDGE_OFFSET`. Не расшифровывать по предположению.
- Коды объёмов: 2746 — срезка обочины, 2753 — подломка кромки.
- Сообщения Robur:
  - `Error` «Невозможно выполнить уширение»;
  - `Warning` «Невозможно создать ровик минимальной ширины слева/справа» — проектная ширина ровика меньше `RECONSTRUCTION_CORRECTION_MIN_TRENCH_*`.

## Реконструкция на заданном участке — `topup_construction,TopupConstruction`

- Тот же механизм реконструкции (`ReconstructConsturction`), но участок задаётся явно двумя узлами и линией досыпки. В docs не описан.
- Указание при вставке: первый узел → второй узел → линия досыпки.
- Свойства: `node1`, `node2` (`CrsNode`), «Линия досыпки» (`earth`, контур).

## Выравнивание покрытия по типам — `renew_construction,RenewConstruction`

- Указание при вставке: первый узел, затем второй.
- Свойства: `node1`, `node2` — узлы привязки (`CrsNode`); в шаблоне — левая и правая кромки.
- Параметры выравнивания — переменная `RENEW_CORRECTION_ITEM`. Её структура и поля, доступные в формуле, не установлены: руководство описывает только общий процесс, а глава `road_tasks/alignment_coating/basic_concepts_and_definitions.md` в локальном комплекте отсутствует. Не объявлять `.Code`, `.Value` и т. п. существующими без схемы или контрольного опыта.
