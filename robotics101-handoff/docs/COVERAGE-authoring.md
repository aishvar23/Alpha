# Visual-kit coverage report (A6)

Method: every expectedVisuals keyword must be in one catalogue entry's `shows` and none in its `cannotShow` (authoring/capabilities.yaml cards + code inventory).

**Overall: 19 of 23 needed visuals covered = 83%** (target 80%: met). Without the kit: 5 of 23 = 22%.

| episode | topic | covered | coverage | gaps |
|---|---|---|---|---|
| 2 | distance_with_light | 7/7 | 100% | - |
| 3 | line_following | 7/8 | 88% | bolt_belly_sensor_side |
| 4 | arms_and_grippers | 5/8 | 62% | grip_strength, dof_joints, gripper_open_close |

| episode | visual | status | covered by | missing |
|---|---|---|---|---|
| 2 | ir_sensor_parts | covered | kit:labeled_parts | - |
| 2 | light_bounce | covered | kit:beam | - |
| 2 | sound_vs_light | covered | kit:compare | - |
| 2 | distance_readout | covered | template:cartoon_rule_board, visual:rule_test, kit:meter | - |
| 2 | tricky_surfaces | covered | kit:beam | - |
| 2 | stop_before_wall | covered | template:cartoon_obstacle_rematch, kit:track_map | - |
| 2 | sta_recap | covered | visual:sense_think_act, kit:flow | - |
| 3 | track_top_down | covered | kit:track_map | - |
| 3 | down_sensor_white_black | covered | kit:compare | - |
| 3 | reading_over_time | covered | kit:meter | - |
| 3 | decision_rules | covered | kit:flow | - |
| 3 | zigzag | covered | kit:track_map | - |
| 3 | one_vs_two_sensors | covered | kit:compare | - |
| 3 | overshoot_corner | covered | kit:track_map | - |
| 3 | bolt_belly_sensor_side | gap | - | bolt_rig_variant, side_view |
| 4 | arm_parts | covered | kit:labeled_parts | - |
| 4 | pick_place_sequence | covered | kit:steps | - |
| 4 | joint_angle | covered | template:cartoon_servo_highfive, visual:servo_dial, kit:meter | - |
| 4 | gripper_types | covered | kit:compare | - |
| 4 | grip_strength | partial | - | squish_animation |
| 4 | dof_joints | gap | - | articulated_arm |
| 4 | gripper_open_close | gap | - | articulated_gripper |
| 4 | noodle_arms_gag | covered | template:cartoon_servo_highfive | - |
