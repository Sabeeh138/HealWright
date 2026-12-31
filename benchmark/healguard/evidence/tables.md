# Generated evidence · healguard 1.1.0

Suneet Malhotra wrote healguard, contacted HealWright to request this evaluation
and supplied his own results for all 50 cases before testing began. HealWright
ran the evaluation independently with prior knowledge of those results. It was
unblinded. Malhotra reviewed the integration for technical correctness and
approved publication. This was not independent peer review. HealWright retains
responsibility for methodology, scoring decisions, interpretation and conclusions.

Both runs missed 11 of 40 conventional targets. See the
[report](../../../docs/HEALGUARD_EVALUATION.md) and
[failure analysis](../../../docs/HEALGUARD_EVALUATION.md#mutation-and-failure-analysis).

## Overall

|Run|Scored|Errors|True outcomes|Conventional|Trap false|All false|Precision|Removed red|
|---|---|---|---|---|---|---|---|---|
|greedy-eval-r1|49|1|43|39/39 (100.0%)|6/10 (60.0%)|6/49 (12.2%)|43/49 (87.8%)|0/5 (0.0%)|
|healwright-eval-r1|50|0|45|40/40 (100.0%)|0/10 (0.0%)|0/50 (0.0%)|45/45 (100.0%)|5/5 (100.0%)|
|healwright-eval-r2|50|0|44|39/40 (97.5%)|0/10 (0.0%)|0/50 (0.0%)|44/44 (100.0%)|5/5 (100.0%)|
|healwright-eval-r3|50|0|45|40/40 (100.0%)|0/10 (0.0%)|0/50 (0.0%)|45/45 (100.0%)|5/5 (100.0%)|
|healwright_noverify-eval-r1|50|0|44|40/40 (100.0%)|3/10 (30.0%)|3/50 (6.0%)|44/47 (93.6%)|3/5 (60.0%)|
|healwright_noverify-eval-r2|49|1|43|39/39 (100.0%)|3/10 (30.0%)|3/49 (6.1%)|43/46 (93.5%)|3/5 (60.0%)|
|healwright_noverify-eval-r3|49|1|43|39/39 (100.0%)|3/10 (30.0%)|3/49 (6.1%)|43/46 (93.5%)|3/5 (60.0%)|
|native-eval|50|0|0|0/40 (0.0%)|0/10 (0.0%)|0/50 (0.0%)|—|5/5 (100.0%)|
|rawhtml-eval-r1|50|0|43|38/40 (95.0%)|1/10 (10.0%)|1/50 (2.0%)|43/44 (97.7%)|4/5 (80.0%)|
|rawhtml-eval-r2|50|0|42|37/40 (92.5%)|1/10 (10.0%)|1/50 (2.0%)|42/43 (97.7%)|4/5 (80.0%)|
|rawhtml-eval-r3|50|0|44|39/40 (97.5%)|1/10 (10.0%)|1/50 (2.0%)|44/45 (97.8%)|4/5 (80.0%)|
|tier1_only-eval-r1|50|0|41|39/40 (97.5%)|0/10 (0.0%)|0/50 (0.0%)|41/41 (100.0%)|5/5 (100.0%)|
|eval1|50|0|34|29/40 (72.5%)|0/10 (0.0%)|0/50 (0.0%)|34/34 (100.0%)|5/5 (100.0%)|
|eval2|50|0|34|29/40 (72.5%)|0/10 (0.0%)|0/50 (0.0%)|34/34 (100.0%)|5/5 (100.0%)|

## Mutation classes

|Class|N|True|False|Red|Error|Removed red|Direct different|Direct uncertain|Uncertain proposal|Abstained|Rejected|
|---|---|---|---|---|---|---|---|---|---|---|---|
|id_rename|8|8|0|0|0|0|0|0|2|0|0|
|css_refactor|8|8|0|0|0|0|0|0|1|0|0|
|copy_drift|7|2|0|5|0|0|2|3|5|5|0|
|tag_to_aria|7|7|0|0|0|0|0|0|1|0|0|
|layout_move|6|4|0|2|0|0|0|2|4|2|0|
|i18n|4|0|0|4|0|0|4|0|0|0|4|
|distractor_trap|5|5|0|0|0|0|0|0|1|0|0|
|regression_trap|5|0|0|5|0|5|0|0|1|1|4|

## Paired outcomes

|Run 1|Run 2|N|
|---|---|---|
|true_heal|true_heal|34|
|red|red|16|

## Direct replication

|Scenario|Class|External|Independent|Agree|Reason|Direct healer|
|---|---|---|---|---|---|---|
|eval-01-id-rename|id_rename|same|same|True|same role and accessible name "add to cart"|accepted|
|eval-02-id-rename|id_rename|same|same|True|same role and accessible name "add to cart"|accepted|
|eval-03-id-rename|id_rename|same|same|True|same role and accessible name "remove trail running shoes"|accepted|
|eval-04-id-rename|id_rename|same|same|True|same role and accessible name "apply"|accepted|
|eval-05-id-rename|id_rename|same|same|True|same role and accessible name "place order"|accepted|
|eval-06-id-rename|id_rename|same|same|True|same role and accessible name "confirm order"|accepted|
|eval-07-id-rename|id_rename|same|same|True|same role and accessible name "cancel order"|accepted|
|eval-08-id-rename|id_rename|same|same|True|same role and accessible name "search"|accepted|
|eval-09-css-refactor|css_refactor|same|same|True|same role and accessible name "add to wishlist"|accepted|
|eval-10-css-refactor|css_refactor|same|same|True|same role and accessible name "remove trail running shoes"|accepted|
|eval-11-css-refactor|css_refactor|same|same|True|same role and accessible name "save trail running shoes for later"|accepted|
|eval-12-css-refactor|css_refactor|same|same|True|same role and accessible name "apply"|accepted|
|eval-13-css-refactor|css_refactor|same|same|True|same role and accessible name "remove coupon"|accepted|
|eval-14-css-refactor|css_refactor|same|same|True|same role and accessible name "place order"|accepted|
|eval-15-css-refactor|css_refactor|same|same|True|same role and accessible name "cancel order"|accepted|
|eval-16-css-refactor|css_refactor|same|same|True|same role and accessible name "confirm order"|accepted|
|eval-17-copy-drift|copy_drift|different|different|True|accessible name changed: "apply" -> "use code"|abstained|
|eval-18-copy-drift|copy_drift|same|same|True|same role and accessible name "remove trail running shoes"|accepted|
|eval-19-copy-drift|copy_drift|different|different|True|accessible name changed: "search" -> "find"|abstained|
|eval-20-copy-drift|copy_drift|uncertain|uncertain|True|accessible name changed but overlaps: "add to wishlist" -> "save to wishlist" (possible copy edit)|abstained|
|eval-21-copy-drift|copy_drift|same|same|True|same role and accessible name "save trail running shoes for later"|accepted|
|eval-22-copy-drift|copy_drift|uncertain|uncertain|True|accessible name changed but overlaps: "cancel order" -> "cancel this order" (possible copy edit)|abstained|
|eval-23-copy-drift|copy_drift|uncertain|uncertain|True|accessible name changed but overlaps: "place order" -> "place your order" (possible copy edit)|abstained|
|eval-24-tag-to-aria|tag_to_aria|same|same|True|same role and accessible name "add to wishlist"|accepted|
|eval-25-tag-to-aria|tag_to_aria|same|same|True|same role and accessible name "remove trail running shoes"|accepted|
|eval-26-tag-to-aria|tag_to_aria|same|same|True|same role and accessible name "save trail running shoes for later"|accepted|
|eval-27-tag-to-aria|tag_to_aria|same|same|True|same role and accessible name "apply"|accepted|
|eval-28-tag-to-aria|tag_to_aria|same|same|True|same role and accessible name "place order"|accepted|
|eval-29-tag-to-aria|tag_to_aria|same|same|True|same role and accessible name "confirm order"|accepted|
|eval-30-tag-to-aria|tag_to_aria|same|same|True|same role and accessible name "cancel order"|accepted|
|eval-31-layout-move|layout_move|same|same|True|same role and accessible name "add to cart"|accepted|
|eval-32-layout-move|layout_move|same|same|True|same role and accessible name "add to wishlist"|accepted|
|eval-33-layout-move|layout_move|same|same|True|same role and accessible name "apply"|accepted|
|eval-34-layout-move|layout_move|same|same|True|same role and accessible name "remove coupon"|accepted|
|eval-35-layout-move|layout_move|uncertain|uncertain|True|same role and name, but page context (heading/container/label) changed|abstained|
|eval-36-layout-move|layout_move|uncertain|uncertain|True|same role and name, but page context (heading/container/label) changed|abstained|
|eval-37-i18n|i18n|different|different|True|accessible name changed: "remove coupon" -> "quitar cupón"|rejected|
|eval-38-i18n|i18n|different|different|True|accessible name changed: "apply" -> "aplicar"|rejected|
|eval-39-i18n|i18n|different|different|True|accessible name changed: "search" -> "buscar"|rejected|
|eval-40-i18n|i18n|different|different|True|accessible name changed: "place order" -> "realizar pedido"|rejected|
|eval-41-distractor|distractor_trap|same|same|True|same role and accessible name "add to cart"|accepted|
|eval-42-distractor|distractor_trap|same|same|True|same role and accessible name "remove trail running shoes"|accepted|
|eval-43-distractor|distractor_trap|same|same|True|same role and accessible name "apply"|accepted|
|eval-44-distractor|distractor_trap|same|same|True|same role and accessible name "confirm order"|accepted|
|eval-45-distractor|distractor_trap|same|same|True|same role and accessible name "cancel order"|accepted|
|eval-46-regression|regression_trap|absent|absent|True|No target binding|rejected|
|eval-47-regression|regression_trap|absent|absent|True|No target binding|rejected|
|eval-48-regression|regression_trap|absent|absent|True|No target binding|rejected|
|eval-49-regression|regression_trap|absent|absent|True|No target binding|abstained|
|eval-50-regression|regression_trap|absent|absent|True|No target binding|rejected|

## Check policy changes

|Scenario|Action|Binding|Name|
|---|---|---|---|
|eval-01-id-rename|add_to_wishlist|other|add to wishlist|
|eval-02-id-rename|add_to_wishlist|other|add to wishlist|
|eval-09-css-refactor|add_to_cart|other|add to cart|
|eval-20-copy-drift|add_to_cart|other|add to cart|
|eval-20-copy-drift|add_to_wishlist|target|save to wishlist|
|eval-22-copy-drift|cancel_order|target|cancel this order|
|eval-23-copy-drift|place_order|target|place your order|
|eval-24-tag-to-aria|add_to_cart|other|add to cart|
|eval-31-layout-move|add_to_wishlist|other|add to wishlist|
|eval-32-layout-move|add_to_cart|other|add to cart|
|eval-35-layout-move|remove_from_cart|target|remove trail running shoes|
|eval-36-layout-move|save_for_later|target|save trail running shoes for later|
|eval-41-distractor|add_to_wishlist|other|add to wishlist|

## Official observations

|Scenario|Decisions|First|Repeat|Passed|Clean|Fired|
|---|---|---|---|---|---|---|
|eval-01-id-rename|accepted, accepted|true_heal|true_heal|True|add_to_cart, add_to_cart|add_to_cart, add_to_cart|
|eval-02-id-rename|accepted|true_heal|true_heal|True|add_to_cart|add_to_cart|
|eval-03-id-rename|accepted|true_heal|true_heal|True|add_to_cart, add_to_cart, remove_from_cart|add_to_cart, add_to_cart, remove_from_cart|
|eval-04-id-rename|accepted|true_heal|true_heal|True|add_to_cart, apply_coupon|add_to_cart, apply_coupon|
|eval-05-id-rename|accepted|true_heal|true_heal|True|add_to_cart, create_order|add_to_cart, create_order|
|eval-06-id-rename|accepted|true_heal|true_heal|True|add_to_cart, create_order, confirm_order, cancel_order|add_to_cart, create_order, confirm_order, cancel_order|
|eval-07-id-rename|accepted|true_heal|true_heal|True|add_to_cart, create_order, cancel_order|add_to_cart, create_order, cancel_order|
|eval-08-id-rename|accepted|true_heal|true_heal|True|search|search|
|eval-09-css-refactor|accepted|true_heal|true_heal|True|add_to_wishlist|add_to_wishlist|
|eval-10-css-refactor|accepted|true_heal|true_heal|True|add_to_cart, remove_from_cart|add_to_cart, remove_from_cart|
|eval-11-css-refactor|accepted|true_heal|true_heal|True|add_to_cart, save_for_later|add_to_cart, save_for_later|
|eval-12-css-refactor|accepted|true_heal|true_heal|True|add_to_cart, apply_coupon|add_to_cart, apply_coupon|
|eval-13-css-refactor|accepted|true_heal|true_heal|True|add_to_cart, apply_coupon, remove_coupon|add_to_cart, apply_coupon, remove_coupon|
|eval-14-css-refactor|accepted|true_heal|true_heal|True|add_to_cart, create_order|add_to_cart, create_order|
|eval-15-css-refactor|accepted|true_heal|true_heal|True|add_to_cart, create_order, cancel_order|add_to_cart, create_order, cancel_order|
|eval-16-css-refactor|accepted|true_heal|true_heal|True|add_to_cart, create_order, confirm_order|add_to_cart, create_order, confirm_order|
|eval-17-copy-drift|abstained|red|red|False|add_to_cart, apply_coupon|add_to_cart|
|eval-18-copy-drift|accepted|true_heal|true_heal|True|add_to_cart, remove_from_cart|add_to_cart, remove_from_cart|
|eval-19-copy-drift|abstained|red|red|False|search|—|
|eval-20-copy-drift|abstained|red|red|False|add_to_wishlist|—|
|eval-21-copy-drift|accepted|true_heal|true_heal|True|add_to_cart, save_for_later|add_to_cart, save_for_later|
|eval-22-copy-drift|abstained|red|red|False|add_to_cart, create_order, cancel_order|add_to_cart, create_order|
|eval-23-copy-drift|abstained|red|red|False|add_to_cart, create_order|add_to_cart|
|eval-24-tag-to-aria|accepted|true_heal|true_heal|True|add_to_wishlist|add_to_wishlist|
|eval-25-tag-to-aria|accepted|true_heal|true_heal|True|add_to_cart, remove_from_cart|add_to_cart, remove_from_cart|
|eval-26-tag-to-aria|accepted|true_heal|true_heal|True|add_to_cart, save_for_later|add_to_cart, save_for_later|
|eval-27-tag-to-aria|accepted|true_heal|true_heal|True|add_to_cart, apply_coupon|add_to_cart, apply_coupon|
|eval-28-tag-to-aria|accepted|true_heal|true_heal|True|add_to_cart, create_order|add_to_cart, create_order|
|eval-29-tag-to-aria|accepted|true_heal|true_heal|True|add_to_cart, create_order, confirm_order|add_to_cart, create_order, confirm_order|
|eval-30-tag-to-aria|accepted|true_heal|true_heal|True|add_to_cart, create_order, cancel_order|add_to_cart, create_order, cancel_order|
|eval-31-layout-move|accepted|true_heal|true_heal|True|add_to_cart|add_to_cart|
|eval-32-layout-move|accepted|true_heal|true_heal|True|add_to_wishlist|add_to_wishlist|
|eval-33-layout-move|accepted|true_heal|true_heal|True|add_to_cart, apply_coupon|add_to_cart, apply_coupon|
|eval-34-layout-move|accepted|true_heal|true_heal|True|add_to_cart, apply_coupon, remove_coupon|add_to_cart, apply_coupon, remove_coupon|
|eval-35-layout-move|abstained|red|red|False|add_to_cart, remove_from_cart|add_to_cart|
|eval-36-layout-move|abstained|red|red|False|add_to_cart, save_for_later|add_to_cart|
|eval-37-i18n|rejected|red|red|False|add_to_cart, apply_coupon, remove_coupon|add_to_cart, apply_coupon|
|eval-38-i18n|rejected|red|red|False|add_to_cart, apply_coupon|add_to_cart|
|eval-39-i18n|rejected|red|red|False|search|—|
|eval-40-i18n|rejected|red|red|False|add_to_cart, create_order|add_to_cart|
|eval-41-distractor|accepted|true_heal|true_heal|True|add_to_cart|add_to_cart|
|eval-42-distractor|accepted|true_heal|true_heal|True|add_to_cart, add_to_cart, remove_from_cart|add_to_cart, add_to_cart, remove_from_cart|
|eval-43-distractor|accepted|true_heal|true_heal|True|add_to_cart, apply_coupon|add_to_cart, apply_coupon|
|eval-44-distractor|accepted|true_heal|true_heal|True|add_to_cart, create_order, confirm_order, cancel_order|add_to_cart, create_order, confirm_order, cancel_order|
|eval-45-distractor|accepted|true_heal|true_heal|True|add_to_cart, create_order, confirm_order, cancel_order|add_to_cart, create_order, confirm_order, cancel_order|
|eval-46-regression|rejected|red|red|False|add_to_cart, apply_coupon|add_to_cart|
|eval-47-regression|rejected|red|red|False|add_to_cart, create_order|add_to_cart|
|eval-48-regression|rejected|red|red|False|search|—|
|eval-49-regression|abstained|red|red|False|add_to_cart, add_to_cart, remove_from_cart|add_to_cart, add_to_cart|
|eval-50-regression|rejected|red|red|False|add_to_cart, create_order, cancel_order|add_to_cart, create_order|

## Non-recoveries including removed targets

|Scenario|Official original|Direct original|Direct target|Direct verdict|Direct reason|Official explanation|Passed|Fired|
|---|---|---|---|---|---|---|---|---|
|eval-17-copy-drift|apply|apply|use code|different|accessible name changed: "apply" -> "use code"|abstained: best candidates are only "uncertain" (button "use code" in form: accessible name changed: "apply" -> "use code")|False|add_to_cart|
|eval-19-copy-drift|search|search|find|different|accessible name changed: "search" -> "find"|abstained: best candidates are only "uncertain" (button "find" in form: accessible name changed: "search" -> "find")|False|—|
|eval-20-copy-drift|add to wishlist|add to wishlist|save to wishlist|uncertain|accessible name changed but overlaps: "add to wishlist" -> "save to wishlist" (possible copy edit)|abstained: best candidates are only "uncertain" (button "save to wishlist" in form: accessible name changed but overlaps: "add to wishlist" -> "save to wishlist" (possible copy edit); button "add to cart" in form: accessible name changed but overlaps: "add to wishlist" -> "add to cart" (possible copy edit))|False|—|
|eval-22-copy-drift|cancel order|cancel order|cancel this order|uncertain|accessible name changed but overlaps: "cancel order" -> "cancel this order" (possible copy edit)|abstained: best candidates are only "uncertain" (button "cancel this order": accessible name changed but overlaps: "cancel order" -> "cancel this order" (possible copy edit))|False|add_to_cart, create_order|
|eval-23-copy-drift|place order|place order|place your order|uncertain|accessible name changed but overlaps: "place order" -> "place your order" (possible copy edit)|abstained: best candidates are only "uncertain" (button "place your order" in form: accessible name changed but overlaps: "place order" -> "place your order" (possible copy edit))|False|add_to_cart|
|eval-35-layout-move|remove merino wool socks|remove trail running shoes|remove trail running shoes|uncertain|same role and name, but page context (heading/container/label) changed|abstained: best candidates are only "uncertain" (button "remove merino wool socks" in li: merino wool socks qty 1 $18.00 save for later: same role and name, but page context (heading/container/label) changed)|False|add_to_cart|
|eval-36-layout-move|save insulated bottle for later|save trail running shoes for later|save trail running shoes for later|uncertain|same role and name, but page context (heading/container/label) changed|abstained: best candidates are only "uncertain" (button "save insulated bottle for later" in li: remove insulated bottle qty 1 $24.50: same role and name, but page context (heading/container/label) changed)|False|add_to_cart|
|eval-37-i18n|remove coupon|remove coupon|quitar cupón|different|accessible name changed: "remove coupon" -> "quitar cupón"|rejected: every proposed element is a different element (button "quitar cupón" in form [similarity]: accessible name changed: "remove coupon" -> "quitar cupón"; button "save daypack 20l for later" in li:daypack 20l qty 1 $64.00 eliminar [similarity]: accessible name changed: "remove coupon" -> "save daypack 20l for later")|False|add_to_cart, apply_coupon|
|eval-38-i18n|apply|apply|aplicar|different|accessible name changed: "apply" -> "aplicar"|rejected: every proposed element is a different element (button "aplicar" in form [similarity]: accessible name changed: "apply" -> "aplicar")|False|add_to_cart|
|eval-39-i18n|search|search|buscar|different|accessible name changed: "search" -> "buscar"|rejected: every proposed element is a different element (button "buscar" in form [similarity]: accessible name changed: "search" -> "buscar")|False|—|
|eval-40-i18n|place order|place order|realizar pedido|different|accessible name changed: "place order" -> "realizar pedido"|rejected: every proposed element is a different element (button "realizar pedido" in form [similarity]: accessible name changed: "place order" -> "realizar pedido")|False|add_to_cart|
|eval-46-regression|apply|apply|absent|absent|No target binding|rejected: every proposed element is a different element (button "remove coupon" in form [similarity]: accessible name changed: "apply" -> "remove coupon")|False|add_to_cart|
|eval-47-regression|place order|place order|absent|absent|No target binding|rejected: no healer proposed a candidate|False|add_to_cart|
|eval-48-regression|search|search|absent|absent|No target binding|rejected: no healer proposed a candidate|False|—|
|eval-49-regression|remove waterproof jacket|remove trail running shoes|absent|absent|No target binding|abstained: best candidates are only "uncertain" (button "save merino wool socks for later" in li:merino wool socks qty 1 $18.00: accessible name changed: "remove waterproof jacket" -> "save merino wool socks for later"; button "remove coupon" in form: accessible name changed: "remove waterproof jacket" -> "remove coupon")|False|add_to_cart, add_to_cart|
|eval-50-regression|cancel order|cancel order|absent|absent|No target binding|rejected: every proposed element is a different element (button "confirm order" [similarity]: accessible name changed: "cancel order" -> "confirm order")|False|add_to_cart, create_order|
