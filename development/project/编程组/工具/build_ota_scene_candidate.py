#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build/run the H39B background-object effect consumer candidate.

Sources:
  * H39 candidate/game (read-only): op34, resource, object manager, adapter.
  * H39B: new object-manager projection + effect runtime + action adapter.

The game tree is materialized with the existing safe helper (never follows
asset junctions).  No H39 or H35 file is edited.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from typing import Any, Dict, Optional, Sequence

sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
H39 = os.path.join(
    ROOT, '子代理工作区', 'ISSUE-20261011-02',
    'dispatch-20261031-node5-ota-object-backend')
OTA = os.path.join(ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原', '编程组', '原作忠实层', 'OTA')
H35_RUNNER = os.path.join(
    ROOT, '子代理工作区', 'ISSUE-20261011-02',
    'dispatch-20261031-node5-ota-k11', 'run_candidate.py')
CANDIDATE = os.path.join(ROOT, '临时', 'ota-transition-production-integration-20261031-34', 'ota-candidate')
VERIFY = os.path.join(ROOT, '临时', 'ota-transition-production-integration-20261031-34', 'ota-verify')
H39_GAME = os.path.join(H39, 'candidate', 'game')
H39_RUNTIME = os.path.join(H39, 'candidate', 'runtime')
H39_ASSETS = os.path.join(H39_GAME, 'ota_assets')
# Batch 60 public families.  These are module sources, not a game/runtime/
# asset deployment: the existing build still copies only its normal candidate.
SHARED60 = os.path.join(ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
                        '编程组', '原作语义')
PRESENTATION60 = os.path.join(SHARED60, 'ota_remaining_presentation')
BITMAP_LAYER60 = os.path.join(SHARED60, 'ota_bitmap_layer')
OTA_PRODUCTION_FAMILY_TJS = [
    ('ota_noise_snow_native.tjs',
     os.path.join(OTA, 'ota_noise_snow_native.tjs')),
    ('ota_noise_snow_adapter.tjs',
     os.path.join(OTA, 'ota_noise_snow_adapter.tjs')),
    ('ota_raster_cross_native.tjs',
     os.path.join(OTA, 'ota_raster_cross_native.tjs')),
    ('ota_raster_cross_adapter.tjs',
     os.path.join(OTA, 'ota_raster_cross_adapter.tjs')),
    ('ota_voice_name_native.tjs',
     os.path.join(OTA, 'ota_voice_name_native.tjs')),
    ('ota_voice_name_adapter.tjs',
     os.path.join(OTA, 'ota_voice_name_adapter.tjs')),
    ('ota_foreground_list_native.tjs',
     os.path.join(OTA, 'ota_foreground_list_native.tjs')),
    ('ota_foreground_list_adapter.tjs',
     os.path.join(OTA, 'ota_foreground_list_adapter.tjs')),
    ('ota_first_scene_actions_native.tjs',
     os.path.join(OTA, 'ota_first_scene_actions_native.tjs')),
    ('ota_scene_continuation_native.tjs',
     os.path.join(OTA, 'ota_scene_continuation_native.tjs')),
    ('ota_scene_state_native.tjs',
     os.path.join(OTA, 'ota_scene_state_native.tjs')),
]
OTA_PRODUCTION_SUPPORT_TJS = [
    ('ui_asset.tjs', os.path.join(
        ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
        'UI组', 'krkr', 'game', 'ui_asset.tjs')),
    ('ui_audio.tjs', os.path.join(
        ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
        '编程组', 'krkr', 'game', 'ui_audio.tjs')),
]
OTA_PRODUCTION_INSTALLER = (
    'ota_object_effects_install.tjs',
    os.path.join(SHARED60, 'ota_object_effects',
                 'ota_object_effects_install.tjs'))
OTA_PRODUCTION_MODULE_EXPECTED = {
    'ota_resource_native.tjs':
        'd24e06af9a9f7d44a3dbc78e0c3a088517780e87d4d91f8c1c837dc4d0cc2f6d',
    'ota_object_resource_data.tjs':
        'fcbc909596bbc9dd0247f67517a37a4272c918155ba1e455728de6694d8cfe21',
    'ota_object_manager_native.tjs':
        '7fbdb337ec1651cdc7c2c21f60d261e5953b69d50b2bf6c13aa52959e4f86070',
    'ota_action_map_provider_native.tjs':
        '07233510b5eaa0250a1aceb8cdc0210c0edd9eb64b677404bc47fb557c1a1571',
    'ota_action_map_provider_adapter.tjs':
        'ef0b542120a77a372719bb55a46d34cbc64d19ea7a5d7c8306ea903b23f9ccf3',
    'ota_object_constructor_native.tjs':
        '9285683c8766cd14c50c07bbd8cef9b69db04622a0ce63841657ee565f818b17',
    'ota_object_action_adapter.tjs':
        'e03b558efbd1ca3f91dd0aca1cb6572037432973d0db5e61027180c8476f2691',
    'ota_noise_snow_native.tjs':
        'a0ba312d68fe744d91d490ca192c9b79936769add1e668cbcaca58415c5fc896',
    'ota_noise_snow_adapter.tjs':
        'eb4d9637d9cb0a2f98d092f05ff296e8722098db04612196e6e6685dbcc5479a',
    'ota_raster_cross_native.tjs':
        'fb7bd8661b8605697d2b8e1dda813bbc3e912e15b061b68b6be864342d8875c8',
    'ota_raster_cross_adapter.tjs':
        '97d49196defb95dcb8f87190b54e7e08ba088ab2e828832287801c87bc09181b',
    'ota_voice_name_native.tjs':
        '8a76964175817a1abd69f3150c9b85367a6aeae2328e3ecc1169916178f25ac3',
    'ota_voice_name_adapter.tjs':
        '6c33a278e3c339ffa0d5f2307a78ce3d41a780123e8413e69e606bb97eee7100',
    'ota_object_effects_install.tjs':
        '1df6d579255f5b07f5770e50f2a05e32afd0dc88b73aa2e9ba633d522408726b',
    'ui_audio.tjs':
        'ff2735c1d2d23390dc483ecb9bbdf7102cffb311051ebd009f26654d8d35b418',
    'ui_asset.tjs':
        '84a49578b1b4f74ec3d7c212c3b28ed45159c9d30ddd182fa3b0f26395885be0',
    'ota_foreground_list_native.tjs':
        '31e963879b1e1280f42f698d5318a7c2d47a7de0eb296037478bb5e115db99c5',
    'ota_foreground_list_adapter.tjs':
        'a120497232d7cfae2ef7a9aab9ff93950d255e30ab17195f32b8affeba97154b',
    'ota_first_scene_actions_native.tjs':
        'e9dcbc92d970afcb374190cbd7349c58dfeebb220a227b4aeaae51bc6fd5d5fa',
    'ota_scene_continuation_native.tjs':
        'd85647e5356192e4a9cb1c7cb2ba40e2d438338e9aea6a04533be2f633d540af',
    'ota_scene_state_native.tjs':
        '5c9984696bd4b6598550519c18146a251a2f272e323c792e902c7021a0b81128',
    'ota_expression_bank_native.tjs':
        '79765f9aa5ad9d3ddc1ad20d90209d9fa39788ba7c8a2805a801142eced59307',
    'ota_expression_bank2_native.tjs':
        '9c00b1c68b9a190674e77036f93680198178cca052cd8b3fb43673f8c9fa3104',
    'ota_expression_bank3_native.tjs':
        '3ee40ab7c40a2fd99f25a3a3d968a629bea068dea42cb9f376c8a987cc980d94',
}
SHARED60_TJS = [
    ('ota_remaining_presentation_native.tjs',
     os.path.join(PRESENTATION60, 'ota_remaining_presentation_native.tjs')),
    ('ota_remaining_presentation_adapter.tjs',
     os.path.join(PRESENTATION60, 'ota_remaining_presentation_adapter.tjs')),
    ('ota_object_layer_native.tjs',
     os.path.join(SHARED60, 'ota_object_effects', 'ota_object_layer_native.tjs')),
    ('ota_bitmap_effect_native.tjs',
     os.path.join(BITMAP_LAYER60, 'ota_bitmap_effect_native.tjs')),
    ('ota_bitmap_effect_adapter.tjs',
     os.path.join(BITMAP_LAYER60, 'ota_bitmap_effect_adapter.tjs')),
    ('ota_bitmap_layer_install.tjs',
     os.path.join(BITMAP_LAYER60, 'ota_bitmap_layer_install.tjs')),
    ('ota_object_effects_native.tjs',
     os.path.join(SHARED60, 'ota_object_effects', 'ota_object_effects_native.tjs')),
    ('ota_object_effects_adapter.tjs',
     os.path.join(SHARED60, 'ota_object_effects', 'ota_object_effects_adapter.tjs')),
    ('ota_bitmap_source_native.tjs',
     os.path.join(SHARED60, 'ota_bitmap_source', 'ota_bitmap_source_native.tjs')),
    ('ota_bitmap_source_adapter.tjs',
     os.path.join(SHARED60, 'ota_bitmap_source', 'ota_bitmap_source_adapter.tjs')),
    ('ota_bitmap_source_layer_bridge.tjs',
     os.path.join(SHARED60, 'ota_bitmap_source', 'ota_object_layer_native.tjs')),
] + OTA_PRODUCTION_FAMILY_TJS
SHARED60_EXPECTED = {
    'ota_remaining_presentation_native.tjs':
        'a4f06dbc3aa398ca962c52c6ea5124fa7a1f5cdc3805affc88d08e52dbebe406',
    'ota_remaining_presentation_adapter.tjs':
        '9a731ee2675edf2acb81155965ccb0f0c68f6f724cebb7839b979116ca9d3f1b',
    'ota_object_layer_native.tjs':
        '00dc181a9a1462e81c46e90fc0746cf6678bde576df7a83a7c7d2a07dda99f9d',
    'ota_bitmap_effect_native.tjs':
        '802be833b030a2a584ce79a3b369540302176533c3afd0be0340b575da79078b',
    'ota_bitmap_effect_adapter.tjs':
        '42f377c1c3de6ad1e64fda7c32446cd1ce9984207be5406ba545506e73832ef1',
    'ota_bitmap_layer_install.tjs':
        '9769a01b0bb0937b41efaf1d484566f8c1a58354badc484ed76f4ace9d1ba902',
    'ota_object_effects_native.tjs':
        '33bfea8e0c22bfdf793bb1f212b52ee4bce2ea11deb94b05988f2ed2daed1020',
    'ota_object_effects_adapter.tjs':
        '6d8e459a56475a7d3cf0313c81922299e09a59990d91280e695882a3f54cdc0b',
    'ota_bitmap_source_native.tjs':
        '63beece9091715f1ab26ff54aefb5bceb2f840f59d5648bd080f75f82ed8f016',
    'ota_bitmap_source_adapter.tjs':
        '9278b15b9c7308eaa3332cc99c2a837052c5555eeaa3cd4dee98145a7319f43b',
    'ota_bitmap_source_layer_bridge.tjs':
        '3222f5d3ce15a4dfa9318e93bedf691b8360d965c1e32f1fe60e4f08797022eb',
    'ota_noise_snow_native.tjs':
        OTA_PRODUCTION_MODULE_EXPECTED['ota_noise_snow_native.tjs'],
    'ota_noise_snow_adapter.tjs':
        OTA_PRODUCTION_MODULE_EXPECTED['ota_noise_snow_adapter.tjs'],
    'ota_raster_cross_native.tjs':
        OTA_PRODUCTION_MODULE_EXPECTED['ota_raster_cross_native.tjs'],
    'ota_raster_cross_adapter.tjs':
        OTA_PRODUCTION_MODULE_EXPECTED['ota_raster_cross_adapter.tjs'],
    'ota_voice_name_native.tjs':
        OTA_PRODUCTION_MODULE_EXPECTED['ota_voice_name_native.tjs'],
    'ota_voice_name_adapter.tjs':
        OTA_PRODUCTION_MODULE_EXPECTED['ota_voice_name_adapter.tjs'],
}

UNIFIED_FAMILY_TJS = [
    ('ota_scene_control_family_native.tjs',
     os.path.join(OTA, 'ota_scene_control_family_native.tjs')),
    ('ota_scene_control_family_adapter.tjs',
     os.path.join(OTA, 'ota_scene_control_family_adapter.tjs')),
    ('ota_object_presentation_family_native.tjs',
     os.path.join(OTA, 'ota_object_presentation_family_native.tjs')),
    ('ota_object_presentation_family_adapter.tjs',
     os.path.join(OTA, 'ota_object_presentation_family_adapter.tjs')),
]
UNIFIED_FAMILY_EXPECTED = {
    'ota_scene_control_family_native.tjs':
        'a9a336964a032201ca323ca2c2dc16dae8ee9cfbd9d70c6eb098ce3f730fe224',
    'ota_scene_control_family_adapter.tjs':
        '4a59935d9b3da5bc1432f69d722b775ef97bc92d9e5a28158246883399aaf761',
    'ota_object_presentation_family_native.tjs':
        '27d98ba7cde1f21acd79f76cd2ac625ed36a785baa8b296b560d0220e06a0970',
    'ota_object_presentation_family_adapter.tjs':
        'dc109345b15ea55e1d0d3f7f6629fa84cfecfff78783582b0acf569e014346e1',
}
SHARED60_TJS += UNIFIED_FAMILY_TJS
SHARED60_EXPECTED.update(UNIFIED_FAMILY_EXPECTED)
APP_ABI_TJS = [
    ('ota_app9c0_receiver_native.tjs',
     os.path.join(OTA, 'ota_app9c0_receiver_native.tjs')),
    ('ota_as_vm_sound_native.tjs',
     os.path.join(OTA, 'ota_as_vm_sound_native.tjs')),
    ('ota_application_abi_native.tjs',
     os.path.join(OTA, 'ota_application_abi_native.tjs')),
    ('ota_application_abi_adapter.tjs',
     os.path.join(OTA, 'ota_application_abi_adapter.tjs')),
]
APP_ABI_EXPECTED = {
    'ota_app9c0_receiver_native.tjs':
        '082d4b9b950362c66c5fa449f88181682f2ebc7d6dadcb7e39f1165df425353a',
    'ota_as_vm_sound_native.tjs':
        '779105d72d4772837702b5ac714eada36f356e61b1fb93c1d01c8feb06e864a9',
    'ota_application_abi_native.tjs':
        'f3f738171b16e721aaeb04052ada481d30c42f42b5678f1c56f974fe81ee32fd',
    'ota_application_abi_adapter.tjs':
        '701e2cc8f9dfe27f4a5296212a85d09774376839a5e4540ac3229a2aa86f83d3',
}
SHARED60_TJS += APP_ABI_TJS
SHARED60_EXPECTED.update(APP_ABI_EXPECTED)
AS_PREFIX_TJS = [
    ('ota_as_prefix_fast_input.tjs',
     os.path.join(OTA, 'ota_as_prefix_fast_input.tjs')),
]
AS_PREFIX_EXPECTED = {
    'ota_as_prefix_fast_input.tjs':
        'a42eb0378926887cf64f0e345966b0256cce22de14c26fa62ff02c5664c0403c',
}
SHARED60_TJS += AS_PREFIX_TJS
SHARED60_EXPECTED.update(AS_PREFIX_EXPECTED)
CROSS_SOURCE_TJS = [
    ('ota_cross_source_semantics_native.tjs',
     os.path.join(OTA, 'ota_cross_source_semantics_native.tjs')),
]
CROSS_SOURCE_EXPECTED = {
    'ota_cross_source_semantics_native.tjs':
        'ea6cae3ecc7150537709d690b96ed6fa637b087d848bc9fd21081ae146259a19',
}
SHARED60_TJS += CROSS_SOURCE_TJS
SHARED60_EXPECTED.update(CROSS_SOURCE_EXPECTED)
UISTORY_SELECTOR_TJS = [
    ('ota_uistorywin_selector_native.tjs',
     os.path.join(OTA, 'ota_uistorywin_selector_native.tjs')),
    ('ota_uistorywin_selector_adapter.tjs',
     os.path.join(OTA, 'ota_uistorywin_selector_adapter.tjs')),
]
UISTORY_SELECTOR_EXPECTED = {
    'ota_uistorywin_selector_native.tjs':
        '8b1f5eb8b5aad90ca4501f881247d394e07696c5957cf285bac67fb243f828ba',
    'ota_uistorywin_selector_adapter.tjs':
        'dbca6c3f68e753d7355eef34d71e5277f0abb9b83391a5c281a55a368f9eff22',
}
SHARED60_TJS += UISTORY_SELECTOR_TJS
SHARED60_EXPECTED.update(UISTORY_SELECTOR_EXPECTED)
UNIFIED_SUBDIR_TJS = [
    ('ota_system_probe/ota_system_state_input_native.tjs',
     os.path.join(OTA, 'ota_system_state_input_native.tjs'),
     'af1ff540ccbfe6d68c3ee974e5f17f22e70c1c775437b9706bbfd435a67737bc'),
    ('ota_system_probe/ota_dispatch_hooks.tjs',
     os.path.join(ROOT, '子代理工作区', 'ISSUE-20261011-02',
                  'dispatch-20261103-thread131-unified-ota-public-integration',
                  'work', 'dispatch.d58.unified.tjs'),
     '6dd77e3e7583d295e9e38c953e040e474a2a59b3f407f55e56f131f41b61711a'),
    ('ota_system_probe/ota_system_manager_native.tjs',
     os.path.join(OTA, 'ota_system_manager_native.tjs'),
     '43b097b4f38da47c4b5e87951abc4e5356bcd3441e39092fcb4fa8f02db03354'),
    ('ota_system_probe/ota_object_constructor_native.tjs',
     os.path.join(OTA, 'ota_object_constructor_native.tjs'),
     '9285683c8766cd14c50c07bbd8cef9b69db04622a0ce63841657ee565f818b17'),
    ('ota_system_probe/ota_app9c0_receiver_native.tjs',
     os.path.join(OTA, 'ota_app9c0_receiver_native.tjs'),
     '082d4b9b950362c66c5fa449f88181682f2ebc7d6dadcb7e39f1165df425353a'),
    ('ota_system_probe/ota_as_vm_sound_native.tjs',
     os.path.join(OTA, 'ota_as_vm_sound_native.tjs'),
     '779105d72d4772837702b5ac714eada36f356e61b1fb93c1d01c8feb06e864a9'),
]
R_SYSTEM = os.path.join(
    ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
    '编程组', '原作忠实层', 'R')
D58_SYSTEM_SOB_BUNDLES = os.path.join(
    'D:\\E盘暂存\\codex借用\\临时',
    'ota-audio-completion-production-20261101-58', 'candidate', 'game',
    'ota_system_probe', 'ota_system_sob_bundles.tjs')
OTA_CONTINUATION_SCENE_GAME = os.path.join(
    ROOT, '子代理工作区', 'ISSUE-20261011-02',
    'dispatch-20261101-node6-ota-abi-recovery-clean',
    'candidate', 'game')
OTA_CONTINUATION_SCENE_DATA = [
    {
        'target': 'ota_scene_13_5a_data.tjs',
        'source': os.path.join(OTA_CONTINUATION_SCENE_GAME,
                               'ota_scene_13_5a_data.tjs'),
        'bytes': 16918,
        'sha256': '9cf56816c76b928a6872a3296feba5a4a73867a4b168172b2728550e14f8fdb0',
    },
    {
        'target': 'ota_scene_13_5a_bundle_data.tjs',
        'source': os.path.join(OTA_CONTINUATION_SCENE_GAME,
                               'ota_scene_13_5a_bundle_data.tjs'),
        'bytes': 630790,
        'sha256': 'd0a84e032bbe63e996493c18158935bcd1bb1e44b8a9d774fa7638d14c2b8437',
    },
    {
        'target': 'ota_scene_13_5b_data.tjs',
        'source': os.path.join(OTA_CONTINUATION_SCENE_GAME,
                               'ota_scene_13_5b_data.tjs'),
        'bytes': 20702,
        'sha256': 'e63bcfd1bc40a2e6085bb5f172a348255ef1c3754befbd2c3b859c3af543ac8a',
    },
    {
        'target': 'ota_scene_13_5b_bundle_data.tjs',
        'source': os.path.join(OTA_CONTINUATION_SCENE_GAME,
                               'ota_scene_13_5b_bundle_data.tjs'),
        'bytes': 731772,
        'sha256': '11fc590be42935e20ada3d5e7a6229cec240eef7f6c2b5fdb0068fd72933a415',
    },
]
NORMAL_SYSTEM_R_MODULES = [
    'r_sob_container_read.tjs',
    'r_sob_copy_relocate.tjs',
    'r_scene_system_sob_provider.tjs',
    'r_native_object_virtual_group.tjs',
    'r_scene_system_config_native.tjs',
    'r_scene_system_string_native.tjs',
    'r_scene_elg_resolver.tjs',
    'r_scene_system_resource_native.tjs',
    'r_scene_system_manager_task_native.tjs',
    'r_scene_system_source_update_native.tjs',
    'r_scene_system_manager_native.tjs',
    'r_scene_system_manager_runtime_native.tjs',
    'r_scene_system_manager_source_adapter.tjs',
    'r_scene_system_424110_native.tjs',
    'r_scene_system_eyecatch_objects.tjs',
    'r_scene_system_manager_draw_native.tjs',
    'r_scene_system_bitmap_blit_native.tjs',
    'r_scene_system_eyecatch_draw_owner.tjs',
    'r_scene_system_resume_actions.tjs',
    'r_scene_system_event_control_native.tjs',
    'r_scene_system_lifecycle_actions.tjs',
    'r_scene_system_app_container_native.tjs',
    'r_scene_system_manager_globals_native.tjs',
    'r_scene_system_timer_bootstrap.tjs',
    'r_scene_system_sob_dispatch.tjs',
    'r_scene_system_presentation_continuation.tjs',
    'r_scene_system_input_continuation.tjs',
    'r_scene_system_native_continuation.tjs',
]
NORMAL_SYSTEM_OTA_MODULES = [
    ('ota_system_probe/ota_native_arguments.tjs',
     os.path.join(OTA, 'ota_native_arguments.tjs')),
    ('ota_system_probe/ota_system_manager_native.tjs',
     os.path.join(OTA, 'ota_system_manager_native.tjs')),
    ('ota_system_probe/ota_system_manager_adapter.tjs',
     os.path.join(OTA, 'ota_system_manager_adapter.tjs')),
    ('ota_system_probe/ota_system_sob_native.tjs',
     os.path.join(OTA, 'ota_system_sob_native.tjs')),
    ('ota_system_probe/ota_system_sob_bundles.tjs', D58_SYSTEM_SOB_BUNDLES),
]
TJS_COPY = [
    ('ota_object_manager_native.tjs', os.path.join(OTA, 'ota_object_manager_native.tjs')),
    ('ota_object_effect_native.tjs', os.path.join(OTA, 'ota_object_effect_native.tjs')),
    ('ota_object_effect_action_adapter.tjs',
     os.path.join(OTA, 'ota_object_effect_action_adapter.tjs')),
    ('ota_renderer_transition_native.tjs',
     os.path.join(OTA, 'ota_renderer_transition_native.tjs')),
    ('ota_renderer_transition_action_adapter.tjs',
     os.path.join(OTA, 'ota_renderer_transition_action_adapter.tjs')),
    ('ota_resource_native.tjs', os.path.join(OTA, 'ota_resource_native.tjs')),
    ('ota_object_resource_data.tjs',
     os.path.join(OTA, 'ota_object_resource_data.tjs')),
    ('ota_action_map_provider_native.tjs',
     os.path.join(OTA, 'ota_action_map_provider_native.tjs')),
    ('ota_action_map_provider_adapter.tjs',
     os.path.join(OTA, 'ota_action_map_provider_adapter.tjs')),
    ('ota_object_constructor_native.tjs',
     os.path.join(OTA, 'ota_object_constructor_native.tjs')),
    ('ota_object_action_adapter.tjs',
     os.path.join(OTA, 'ota_object_action_adapter.tjs')),
    ('ota_scene_state_native.tjs',
     os.path.join(OTA, 'ota_scene_state_native.tjs')),
    ('ota_expression_bank_native.tjs',
     os.path.join(OTA, 'ota_expression_bank_native.tjs')),
    ('ota_expression_bank2_native.tjs',
     os.path.join(OTA, 'ota_expression_bank2_native.tjs')),
    ('ota_expression_bank3_native.tjs',
     os.path.join(OTA, 'ota_expression_bank3_native.tjs')),
] + [OTA_PRODUCTION_INSTALLER] + OTA_PRODUCTION_SUPPORT_TJS + SHARED60_TJS

# Batch 58: op113 fade/stop + source completion wait.  The module is layered on
# the existing 55 (op119) + 53 (op99/100) normal candidate; it never rebuilds or
# replaces the 39 bank / op115 / R player.
AUDIO_COMPLETION_D_ROOT = os.path.join(
    'D:\\E盘暂存\\codex借用\\临时',
    'ota-audio-completion-production-20261101-58')
AUDIO_COMPLETION_BASE = os.path.join(
    'D:\\E盘暂存\\codex借用\\临时',
    'ota-shared-se-family-production-20261101-55', 'candidate')
AUDIO_COMPLETION_TJS = [
    ('ota_audio_completion_native.tjs',
     os.path.join(OTA, 'ota_audio_completion_native.tjs')),
    ('ota_audio_completion_adapter.tjs',
     os.path.join(OTA, 'ota_audio_completion_adapter.tjs')),
]
AUDIO_COMPLETION_EXPECTED = {
    'ota_scene_audio_native.tjs':
        '9fad7b44403aea6ea2b7304c2c0591fd0d682346338ef73209e509e995a997c7',
    'ota_extended_audio_native.tjs':
        'bb833dd32ce8e50f205df90745daebf8f438ebaa689b0eba960c98c104855fc1',
    'ota_extended_audio_adapter.tjs':
        '69183b9148c35b0ec84d454b0835b889ffe24cdc8915768f8de6db133c13256c',
    'ota_extended_actions_native.tjs':
        '02ee7f74cd089aa16c9a7826efbc3572bd7a4961900654fa888e2ba756d478e8',
    'ota_extended_actions_adapter.tjs':
        '91304472524089ca95a94b921d875ee023d51426c777f692561c8986f0c8161a',
}
AUDIO_COMPLETION_ANCHOR = "Scripts.execStorage('ota_extended_actions_adapter.tjs');"
OTA_UI_STORY_BINDINGS_SOURCE = os.path.join(
    OTA, 'ota_ui_story_asset_bindings.tjs')
OTA_UI_STORY_BINDINGS_TARGET = 'ota_ui_story_asset_bindings.tjs'
OTA_UI_STORY_BINDINGS_BYTES = 110371
OTA_UI_STORY_BINDINGS_SHA256 = (
    'b8d88fe9bbcfe78affbd25c7cfc805ca313eb47ff94cd2505a969665e65ad4f7')
OTA_UI_STORY_BINDINGS_PREV_BYTES = 79960
OTA_UI_STORY_BINDINGS_PREV_SHA256 = (
    '9cf036b7dac8ded0564dce8d128dbf319129bdc3e3d2b9d74ee4cff7e511e7cb')
OTA_UI_STORY_BINDINGS_LEGACY_BYTES = 103934
OTA_UI_STORY_BINDINGS_LEGACY_SHA256 = (
    '986dc2f5ffa52570767573f81212a0e7f776a4531c646a3cab9801f094da219f')
OTA_UI_ASSET_BASE_SHA256 = (
    '16a42fa27a80fedadf713aa1937d924135c514849e3efb8974c2885c6aade08a')
OTA_UI_ASSET_PATCHED_SHA256 = (
    '84a49578b1b4f74ec3d7c212c3b28ed45159c9d30ddd182fa3b0f26395885be0')
OTA_PRODUCTION_ASSET_COPY = [
    {
        'family': '134-noise-snow',
        'resource_key': 'ota_assets/ota_noise.png',
        'source': os.path.join(
            ROOT, '子代理工作区', 'ISSUE-20261011-02',
            'dispatch-20261101-thread134-ota-noise-snow-family',
            'assets', 'sys', 'ota_noise.png'),
        'target': 'ota_assets/ota_noise.png',
        'bytes': 461224,
        'sha256': 'b46ca348c704aa5481077489a8082ca342a432303def3c94ea470e4050ceea09',
    },
    {
        'family': '134-noise-snow',
        'resource_key': 'ota_assets/ota_snow_0.png',
        'source': os.path.join(
            ROOT, '子代理工作区', 'ISSUE-20261011-02',
            'dispatch-20261101-thread134-ota-noise-snow-family',
            'assets', 'sys', 'ota_snow_0.png'),
        'target': 'ota_assets/ota_snow_0.png',
        'bytes': 125,
        'sha256': 'dd356959187a6af05c77f3a6e1ca70a9eb0e1d5a61504465ac0fe583a169880d',
    },
    {
        'family': '134-noise-snow',
        'resource_key': 'ota_assets/ota_snow_1.png',
        'source': os.path.join(
            ROOT, '子代理工作区', 'ISSUE-20261011-02',
            'dispatch-20261101-thread134-ota-noise-snow-family',
            'assets', 'sys', 'ota_snow_1.png'),
        'target': 'ota_assets/ota_snow_1.png',
        'bytes': 165,
        'sha256': '0143ede0675dcd84e2952d4b979482f220e371b7504e9a8be761b9adc9e3b37e',
    },
    {
        'family': '134-noise-snow',
        'resource_key': 'ota_assets/ota_snow_2.png',
        'source': os.path.join(
            ROOT, '子代理工作区', 'ISSUE-20261011-02',
            'dispatch-20261101-thread134-ota-noise-snow-family',
            'assets', 'sys', 'ota_snow_2.png'),
        'target': 'ota_assets/ota_snow_2.png',
        'bytes': 208,
        'sha256': 'e2adf0ebf5dc534e0187c277b4944071bf91f74bea8b1d41adeaa85f97a5227d',
    },
    {
        'family': '134-noise-snow',
        'resource_key': 'ota_assets/ota_snow_3.png',
        'source': os.path.join(
            ROOT, '子代理工作区', 'ISSUE-20261011-02',
            'dispatch-20261101-thread134-ota-noise-snow-family',
            'assets', 'sys', 'ota_snow_3.png'),
        'target': 'ota_assets/ota_snow_3.png',
        'bytes': 248,
        'sha256': '8d38b3c2eef1162facc05e6fb8d6e00e242fa3569236dfda40bc4f7eeca603a6',
    },
    {
        'family': '134-noise-snow',
        'resource_key': 'ota_assets/ota_snow_4.png',
        'source': os.path.join(
            ROOT, '子代理工作区', 'ISSUE-20261011-02',
            'dispatch-20261101-thread134-ota-noise-snow-family',
            'assets', 'sys', 'ota_snow_4.png'),
        'target': 'ota_assets/ota_snow_4.png',
        'bytes': 298,
        'sha256': '9208e3235e03e9b3dd6c8d8c2a0ea4868cda79d204d048465c37f7d8b85c037d',
    },
    {
        'family': '137-voice-name',
        'resource_key': 'AI__SP15',
        'source': os.path.join(
            ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
            '资源组', 'krkr素材库', 'ota', 'voice', 'ota_ai__sp15.ogg'),
        'target': 'ota/voice/ota_ai__sp15.ogg',
        'bytes': 12640,
        'sha256': '6cfec960518dd3fe6349ddb0d4a1613b49c78134d6b1e112044ac60dc25b35ea',
    },
    {
        'family': '137-voice-name',
        'resource_key': 'AKI_SP04',
        'source': os.path.join(
            ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
            '资源组', 'krkr素材库', 'ota', 'voice', 'ota_aki_sp04.ogg'),
        'target': 'ota/voice/ota_aki_sp04.ogg',
        'bytes': 14731,
        'sha256': 'aeccafaa0d03bbdc846affb223cae7947722426b2711ae9f98872a778aeb63b7',
    },
    {
        'family': '137-voice-name',
        'resource_key': 'KOB_SP15',
        'source': os.path.join(
            ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
            '资源组', 'krkr素材库', 'ota', 'voice', 'ota_kob_sp15.ogg'),
        'target': 'ota/voice/ota_kob_sp15.ogg',
        'bytes': 22156,
        'sha256': 'c9e7c25bf75f57fe676f1281559cc7c2b22d6a880162318a72569360fa68674b',
    },
    {
        'family': '137-voice-name',
        'resource_key': 'NAR_SP15',
        'source': os.path.join(
            ROOT, '工程', '我们没有翅膀——格雷塔迦露德与柳木原',
            '资源组', 'krkr素材库', 'ota', 'voice', 'ota_nar_sp15.ogg'),
        'target': 'ota/voice/ota_nar_sp15.ogg',
        'bytes': 13575,
        'sha256': 'f9b5e36f8780d9813613828df544c96cfd482a13ac187e6ba9abdcd1c0ade76a',
    },
]


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        while True:
            b = f.read(1024 * 1024)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def write_json(path: str, value: Any) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        json.dump(value, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write('\n')


def load_module(path: str, name: str) -> Any:
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError('module import failed: ' + path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def fresh_candidate() -> None:
    target = os.path.abspath(CANDIDATE)
    allowed = os.path.abspath(os.path.join(ROOT, '临时', 'ota-transition-production-integration-20261031-34'))
    if os.path.commonpath([target, allowed]) != allowed:
        raise RuntimeError('candidate path escaped task root: ' + target)
    if os.path.isdir(target):
        shutil.rmtree(target, ignore_errors=False)
    os.makedirs(target)


def patch_config(config_path: str) -> None:
    with open(config_path, 'r', encoding='utf-8', newline='') as f:
        text = f.read()
    newline = '\r\n' if '\r\n' in text else '\n'
    lines = text.splitlines(keepends=True)

    def module_call(line: str) -> Optional[str]:
        match = re.fullmatch(
            r"([ \t]*)Scripts\.execStorage\(\s*(['\"])([^'\"]+)\2\s*\);[ \t]*",
            line.rstrip('\r\n'))
        return match.group(3) if match else None

    legacy_provider_calls = (
        'ota_param_marshal.tjs', 'ota_action_native.tjs',
        'ota_native_provider.tjs')
    for name in legacy_provider_calls:
        matches = [i for i, line in enumerate(lines) if module_call(line) == name]
        if len(matches) != 1:
            raise RuntimeError('expected one legacy provider call: ' + name)
        del lines[matches[0]]

    previous_core_order = (
        'ota_resource_native.tjs', 'ota_object_manager_native.tjs',
        'ota_object_resource_data.tjs', 'ota_object_action_adapter.tjs')
    previous_positions = [
        i for i, line in enumerate(lines)
        if module_call(line) in previous_core_order]
    contiguous_positions = (
        list(range(previous_positions[0],
                   previous_positions[0] + len(previous_core_order)))
        if previous_positions else [])
    if (len(previous_positions) != len(previous_core_order) or
            previous_positions != contiguous_positions):
        raise RuntimeError('base OTA consumer loader block is missing or reordered')
    actual_previous = tuple(module_call(lines[i]) for i in previous_positions)
    if actual_previous != previous_core_order:
        raise RuntimeError('base OTA consumer loader order changed: ' +
                           ','.join(str(x) for x in actual_previous))
    first_line = lines[previous_positions[0]]
    indent = first_line[:len(first_line) - len(first_line.lstrip(' \t'))]
    provider_core_order = (
        'ota_resource_native.tjs', 'ota_object_resource_data.tjs',
        'ota_object_layer_native.tjs', 'ota_object_manager_native.tjs',
        'ota_action_map_provider_native.tjs',
        'ota_action_map_provider_adapter.tjs',
        'ota_object_constructor_native.tjs',
        'ota_object_action_adapter.tjs')
    replacement = [
        indent + "Scripts.execStorage('%s');" % name + newline
        for name in provider_core_order]
    lines[previous_positions[0]:previous_positions[-1] + 1] = replacement
    text = ''.join(lines)

    anchor = 'Scripts.execStorage("ota_object_action_adapter.tjs");'
    if anchor not in text:
        anchor = "Scripts.execStorage('ota_object_action_adapter.tjs');"
    idx = text.find(anchor)
    if idx < 0:
        raise RuntimeError('config anchor missing: ota_object_action_adapter.tjs')
    if "Scripts.execStorage('ota_object_effect_action_adapter.tjs');" in text:
        raise RuntimeError('config already contains effect adapter')
    if "Scripts.execStorage('ota_remaining_presentation_native.tjs');" in text:
        raise RuntimeError('config already contains batch-60 shared family')
    line_end = text.find('\n', idx)
    if line_end < 0:
        raise RuntimeError('config anchor line end missing')
    insert = (
        "    Scripts.execStorage('ota_remaining_presentation_native.tjs');" + newline +
        "    Scripts.execStorage('ota_remaining_presentation_adapter.tjs');" + newline +
        "    Scripts.execStorage('ota_bitmap_layer_install.tjs');" + newline +
        "    Scripts.execStorage('ota_object_effect_native.tjs');" + newline +
        "    Scripts.execStorage('ota_object_effect_action_adapter.tjs');" + newline +
        "    Scripts.execStorage('ota_renderer_transition_native.tjs');" + newline +
        "    Scripts.execStorage('ota_renderer_transition_action_adapter.tjs');" + newline)
    text = text[:line_end + 1] + insert + text[line_end + 1:]
    with open(config_path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)


def write_start_scripts() -> None:
    normal = (
        '@echo off\r\n'
        'rem H39B diagnostic: real op34/op48 dispatch + background effect timer.\r\n'
        'cd /d "%~dp0runtime"\r\n'
        'if not exist "%~dp0savedata" mkdir "%~dp0savedata"\r\n'
        'start "" "%~dp0runtime\\tvpwin32.exe" "%~dp0game" '
        '-datapath="%~dp0savedata\\" -logdir="%~dp0savedata\\" -userconf=no\r\n')
    auto = (
        '@echo off\r\n'
        'cd /d "%~dp0runtime"\r\n'
        'if not exist "%~dp0savedata" mkdir "%~dp0savedata"\r\n'
        '"%~dp0runtime\\tvpwin32.exe" "%~dp0game" '
        '-datapath="%~dp0savedata\\" -logdir="%~dp0savedata\\" -userconf=no\r\n')
    with open(os.path.join(CANDIDATE, 'start.cmd'), 'wb') as f:
        f.write(normal.encode('ascii'))
    with open(os.path.join(CANDIDATE, 'start_auto.cmd'), 'wb') as f:
        f.write(auto.encode('ascii'))


def build() -> Dict[str, Any]:
    if not os.path.isdir(H39_GAME) or not os.path.isdir(H39_RUNTIME):
        raise RuntimeError('H39 candidate missing: ' + H39)
    h35 = load_module(H35_RUNNER, 'ota_h35_runner')
    fresh_candidate()
    game = os.path.join(CANDIDATE, 'game')
    runtime = os.path.join(CANDIDATE, 'runtime')
    materialized = h35._materialize_game(H39_GAME, game)
    shutil.copytree(H39_RUNTIME, runtime)
    for _name, src in TJS_COPY:
        if not os.path.isfile(src):
            raise RuntimeError('required source missing: ' + src)
        expected = OTA_PRODUCTION_MODULE_EXPECTED.get(_name)
        if expected is not None:
            source_sha = sha256_file(src)
            if source_sha != expected:
                raise RuntimeError(
                    'production source sha mismatch: %s %s != %s' %
                    (_name, source_sha, expected))
        shutil.copyfile(src, os.path.join(game, os.path.basename(src)))
    shared60 = {}
    for name, _src in SHARED60_TJS:
        path = os.path.join(game, name)
        actual = sha256_file(path)
        expected = SHARED60_EXPECTED[name]
        if actual != expected:
            raise RuntimeError('batch-60 module sha mismatch: %s %s != %s' %
                               (name, actual, expected))
        shared60[name] = {
            'bytes': os.path.getsize(path),
            'sha256': actual,
        }
    ota_production_modules = {}
    for name, expected in OTA_PRODUCTION_MODULE_EXPECTED.items():
        path = os.path.join(game, name)
        actual = sha256_file(path)
        if actual != expected:
            raise RuntimeError('production module sha mismatch: %s %s != %s' %
                               (name, actual, expected))
        ota_production_modules[name] = {
            'bytes': os.path.getsize(path),
            'sha256': actual,
        }
    if not os.path.isdir(H39_ASSETS):
        raise RuntimeError('H39 ota_assets missing: ' + H39_ASSETS)
    if not os.path.isfile(os.path.join(game, 'ota_assets', 'bg18b.png')):
        raise RuntimeError('materialized bg18b.png missing')
    patch_config(os.path.join(game, 'ota_config.tjs'))
    write_start_scripts()
    with open(os.path.join(CANDIDATE, 'README_OTA.txt'), 'wb') as f:
        f.write((
            'H39B OTA background effect consumer\r\n'
            'Normal: start.cmd\r\n'
            'Source: 13_4f.tob 1316 op18 -> 1337 op34 -> 1372 op48 -> 1395 op95\r\n'
            'op34 binds PIC\\BG18B.ELG; op48 starts a 25ms x 50 frame right pan;'
            ' op95/op91 renderer transition is implemented; op115 is next and not mapped.\r\n'
        ).encode('utf-8'))
    info = {
        'schema': 'ota-object-effect-build/1',
        'candidate': CANDIDATE,
        'source_h39': H39,
        'materialized': materialized,
        'runtime_exe_sha256': sha256_file(os.path.join(runtime, 'tvpwin32.exe')),
        'modules': {os.path.basename(src): sha256_file(src) for _n, src in TJS_COPY},
        'shared_family60': shared60,
        'ota_production_modules': ota_production_modules,
        'shared_family60_install_order': [
            'ota_remaining_presentation_native.tjs',
            'ota_remaining_presentation_adapter.tjs',
            'ota_bitmap_layer_install.tjs',
        ],
        'ota_provider_consumer_install_order': [
            'ota_resource_native.tjs',
            'ota_object_resource_data.tjs',
            'ota_object_layer_native.tjs',
            'ota_object_manager_native.tjs',
            'ota_action_map_provider_native.tjs',
            'ota_action_map_provider_adapter.tjs',
            'ota_object_constructor_native.tjs',
            'ota_object_action_adapter.tjs',
        ],
        'ota_dispatch_hooks': {
            'loaded': False,
            'reason': 'This component consumer does not load the formal G dispatcher hook. If enabled in a later composition, install it after the provider and object-action adapters so it wraps the installed provider.',
        },
        'ota_bitmap_layer_install_order': [
            'ota_bitmap_source_adapter.tjs',
            'ota_raster_cross_native.tjs',
            'ota_raster_cross_adapter.tjs',
        ],
        'normal_entry': os.path.join(CANDIDATE, 'start.cmd'),
        'auto_entry': os.path.join(CANDIDATE, 'start_auto.cmd'),
        'contract': {
            'screen': '800x600 (native draw rect 0x438132/0x438137)',
            'image': 'PIC\\BG18B.ELG -> 1200x600',
            'pan_range_px': 400,
            'frame_ms': 25,
            'frame_count': 50,
            'duration_ms': 1250,
            'source': '13_4f.tob @1316 op18 -> 1337 op34 -> 1372 op48',
            'next_unimplemented': '1442 op115 (next family)',
        },
    }
    write_json(os.path.join(CANDIDATE, 'build.json'), info)
    return info


def fresh_verify() -> None:
    target = os.path.abspath(VERIFY)
    allowed = os.path.abspath(os.path.join(ROOT, '临时', 'ota-transition-production-integration-20261031-34'))
    if os.path.commonpath([target, allowed]) != allowed:
        raise RuntimeError('verify path escaped task root: ' + target)
    if os.path.isdir(target):
        shutil.rmtree(target, ignore_errors=False)
    os.makedirs(target)


def run(timeout: int) -> Dict[str, Any]:
    h35 = load_module(H35_RUNNER, 'ota_h35_runner_run')
    fresh_verify()
    result = h35.run_candidate(CANDIDATE, VERIFY, timeout)
    try:
        verifier = load_module(os.path.join(ROOT, '子代理工作区', 'ISSUE-20261011-02', 'dispatch-20261031-node5-ota-object-effect-consumer', 'verify_effect_group.py'),
                               'ota_h39b_verifier_runview')
        text = verifier.read_log(os.path.join(VERIFY, 'console.log'))
        result['full_log_view'] = verifier.parse_next(text)
    except Exception as exc:
        result['full_log_view'] = {'error': type(exc).__name__ + ': ' + str(exc)[:200]}
    write_json(os.path.join(VERIFY, 'run.json'), result)
    return result


def build_first_scene_from_c() -> None:
    """G production adapter for the frozen 39D first-scene assembly.

    Builds the verified C candidate first, then reuses the frozen 39D assembly
    as a library with G C candidate as base, G/OTA sources, and a D task root.
    """
    import importlib.util as _ilu
    h39d = os.path.join(str(ROOT), '子代理工作区', 'ISSUE-20261011-02',
                        'dispatch-20261031-node5-ota-first-scene-continuation')
    basespec = _ilu.spec_from_file_location('h39d_build_g', os.path.join(h39d, 'build_candidate.py'))
    if basespec is None or basespec.loader is None:
        raise RuntimeError('39D build helper missing')
    m = _ilu.module_from_spec(basespec)
    basespec.loader.exec_module(m)
    dout = r'D:\E盘暂存\codex借用\临时\ota-first-scene-production-integration-20261031-39'
    m.D_ROOT = dout
    m.CANDIDATE = os.path.join(dout, 'candidate')
    m.VERIFY = os.path.join(dout, 'verify-run')
    m.H39C_GAME = os.path.join(CANDIDATE, 'game')
    m.H39C_RUNTIME = os.path.join(CANDIDATE, 'runtime')
    pairs = []
    for name, _old in m.TJS_COPY:
        source = os.path.join(OTA, name)
        if name == 'ota_object_resource_data.tjs':
            if not os.path.isfile(source):
                raise RuntimeError(
                    'canonical OTA object resource data missing: ' + source)
        elif not os.path.isfile(source):
            source = os.path.join(m.H39C_GAME, name)
        pairs.append((name, source))
    m.TJS_COPY = pairs
    os.makedirs(dout, exist_ok=True)
    m.build()
    write_json(os.path.join(dout, 'g-build.json'), {
        'ok': 1, 'base': CANDIDATE, 'candidate': m.CANDIDATE,
        'actions': os.path.join(OTA, 'ota_first_scene_actions_native.tjs'),
    })


def _utc_now() -> str:
    return _dt.datetime.now(_dt.timezone.utc).isoformat()


def _is_reparse(path: str) -> bool:
    try:
        st = os.lstat(path)
    except OSError:
        return False
    if stat.S_ISLNK(st.st_mode):
        return True
    attrs = getattr(st, 'st_file_attributes', 0)
    return bool(attrs & getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400))


def _tree_bytes(root: str) -> Dict[str, Any]:
    """Sum real files without descending into junctions or reparse points."""
    total = 0
    files = 0
    largest = 0
    for base, dirs, names in os.walk(root, followlinks=False):
        dirs[:] = [d for d in dirs
                   if not _is_reparse(os.path.join(base, d))]
        for name in names:
            path = os.path.join(base, name)
            try:
                st = os.lstat(path)
            except OSError:
                continue
            if _is_reparse(path):
                continue
            total += int(st.st_size)
            files += 1
            if st.st_size > largest:
                largest = int(st.st_size)
    return {'files': files, 'bytes': total, 'largest_file_bytes': largest}


def patch_audio_completion_config(config_path: str) -> Dict[str, Any]:
    """Insert the op113 native+adapter after the existing 99/100 adapter."""
    with open(config_path, 'r', encoding='utf-8', newline='') as f:
        text = f.read()
    if 'ota_audio_completion_native.tjs' in text:
        raise RuntimeError('config already contains completion native: ' +
                           config_path)
    anchor = AUDIO_COMPLETION_ANCHOR
    if anchor not in text:
        anchor = anchor.replace("'", '"')
    if text.count(anchor) != 1:
        raise RuntimeError('completion anchor count != 1: %d' %
                           text.count(anchor))
    idx = text.find(anchor)
    line_start = text.rfind('\n', 0, idx) + 1
    line_end = text.find('\n', idx)
    if line_end < 0:
        raise RuntimeError('completion anchor line has no newline')
    indent = text[line_start:idx]
    if indent.strip() != '':
        raise RuntimeError('unexpected completion anchor indent')
    newline = '\r\n' if '\r\n' in text else '\n'
    insert = (
        indent + "Scripts.execStorage('ota_audio_completion_native.tjs');" +
        newline +
        indent + "Scripts.execStorage('ota_audio_completion_adapter.tjs');" +
        newline)
    new_text = text[:line_end + 1] + insert + text[line_end + 1:]

    order = [
        'ota_scene_audio_native.tjs',
        'OTAAudioInstall();',
        'ota_extended_audio_native.tjs',
        'ota_extended_audio_adapter.tjs',
        'ota_extended_actions_native.tjs',
        'ota_extended_actions_adapter.tjs',
        'ota_audio_completion_native.tjs',
        'ota_audio_completion_adapter.tjs',
        'ota_cold_declaration_bank_data.tjs',
    ]
    positions = []
    for token in order:
        at = new_text.find(token)
        if at < 0:
            raise RuntimeError('install-order token missing: ' + token)
        positions.append(at)
    if positions != sorted(positions):
        raise RuntimeError('completion install order is not increasing')
    if new_text.count('ota_audio_completion_native.tjs') != 1:
        raise RuntimeError('completion native appears more than once')

    before = sha256_file(config_path)
    with open(config_path, 'w', encoding='utf-8', newline='') as f:
        f.write(new_text)
    return {
        'path': config_path,
        'sha256_before': before,
        'sha256_after': sha256_file(config_path),
        'inserted_after': anchor,
        'inserted': [
            "Scripts.execStorage('ota_audio_completion_native.tjs');",
            "Scripts.execStorage('ota_audio_completion_adapter.tjs');",
        ],
        'install_order': order,
        'line_count': len(new_text.splitlines()),
    }


def install_audio_completion(game: str, config_path: str) -> Dict[str, Any]:
    modules: Dict[str, Any] = {}
    for name, src in AUDIO_COMPLETION_TJS:
        if not os.path.isfile(src):
            raise RuntimeError('completion source missing: ' + src)
        dst = os.path.join(game, name)
        shutil.copy2(src, dst)
        modules[name] = {
            'source': src,
            'bytes': os.path.getsize(dst),
            'sha256': sha256_file(dst),
        }
    return {
        'modules': modules,
        'config': patch_audio_completion_config(config_path),
    }


def install_ota_production_modules(game: str) -> Dict[str, Any]:
    """Copy the existing 60 family plus OTA continuation and production providers."""
    modules: Dict[str, Any] = {}
    sources = [
        ('ota_object_resource_data.tjs',
         os.path.join(OTA, 'ota_object_resource_data.tjs')),
        ('ota_scene_state_native.tjs',
         os.path.join(OTA, 'ota_scene_state_native.tjs')),
        ('ota_expression_bank_native.tjs',
         os.path.join(OTA, 'ota_expression_bank_native.tjs')),
        ('ota_expression_bank2_native.tjs',
         os.path.join(OTA, 'ota_expression_bank2_native.tjs')),
        ('ota_expression_bank3_native.tjs',
         os.path.join(OTA, 'ota_expression_bank3_native.tjs')),
    ] + OTA_PRODUCTION_SUPPORT_TJS + [OTA_PRODUCTION_INSTALLER] + SHARED60_TJS
    for name, src in sources:
        expected = SHARED60_EXPECTED.get(
            name, OTA_PRODUCTION_MODULE_EXPECTED.get(name))
        if expected is None:
            raise RuntimeError('production module has no SHA lock: ' + name)
        if not os.path.isfile(src):
            raise RuntimeError('production module source missing: ' + src)
        source_sha = sha256_file(src)
        if source_sha != expected:
            raise RuntimeError('production module sha mismatch: %s %s != %s' %
                               (name, source_sha, expected))
        dst = os.path.join(game, name)
        shutil.copy2(src, dst)
        target_sha = sha256_file(dst)
        if target_sha != expected:
            raise RuntimeError('production module copy sha mismatch: ' + name)
        modules[name] = {
            'source': src,
            'target': dst,
            'bytes': os.path.getsize(dst),
            'sha256': target_sha,
        }
    for target, src, expected in UNIFIED_SUBDIR_TJS:
        if not os.path.isfile(src):
            raise RuntimeError('production subdir source missing: ' + src)
        source_sha = sha256_file(src)
        if source_sha != expected:
            raise RuntimeError('production subdir sha mismatch: %s %s != %s' %
                               (target, source_sha, expected))
        dst = os.path.join(game, *target.split('/'))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        target_sha = sha256_file(dst)
        if target_sha != expected:
            raise RuntimeError('production subdir copy sha mismatch: ' + target)
        modules[target] = {
            'source': src,
            'target': dst,
            'bytes': os.path.getsize(dst),
            'sha256': target_sha,
        }
    return modules


def copy_ota_production_assets(game: str) -> Sequence[Dict[str, Any]]:
    """Package the six existing 134 PNGs and four catalogued 137 OGGs."""
    rows = []
    for source_row in OTA_PRODUCTION_ASSET_COPY:
        src = source_row['source']
        if not os.path.isfile(src):
            raise RuntimeError('production asset source missing: ' + src)
        source_bytes = os.path.getsize(src)
        source_sha = sha256_file(src)
        if (source_bytes != source_row['bytes'] or
                source_sha != source_row['sha256']):
            raise RuntimeError('production asset source mismatch: ' + src)
        dst = os.path.join(game, *source_row['target'].split('/'))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        target_bytes = os.path.getsize(dst)
        target_sha = sha256_file(dst)
        if target_bytes != source_bytes or target_sha != source_sha:
            raise RuntimeError('production asset copy mismatch: ' + dst)
        rows.append({
            'family': source_row['family'],
            'resource_key': source_row['resource_key'],
            'source': src,
            'target': dst,
            'runtime_path': source_row['target'],
            'bytes': target_bytes,
            'sha256': target_sha,
        })
    return rows


def copy_ota_continuation_scene_data(game: str) -> Sequence[Dict[str, Any]]:
    """Install source-derived 13_5a/13_5b tables and existing TOB exports."""
    rows = []
    for source_row in OTA_CONTINUATION_SCENE_DATA:
        src = source_row['source']
        if not os.path.isfile(src):
            raise RuntimeError('continuation scene source missing: ' + src)
        source_bytes = os.path.getsize(src)
        source_sha = sha256_file(src)
        if (source_bytes != source_row['bytes'] or
                source_sha != source_row['sha256']):
            raise RuntimeError('continuation scene source mismatch: ' + src)
        dst = os.path.join(game, source_row['target'])
        if os.path.exists(dst):
            target_sha = sha256_file(dst)
            if (os.path.getsize(dst) != source_bytes or
                    target_sha != source_sha):
                raise RuntimeError('continuation scene target already differs: ' + dst)
        else:
            shutil.copy2(src, dst)
        target_bytes = os.path.getsize(dst)
        target_sha = sha256_file(dst)
        if target_bytes != source_bytes or target_sha != source_sha:
            raise RuntimeError('continuation scene copy mismatch: ' + dst)
        rows.append({
            'target': dst,
            'bytes': target_bytes,
            'sha256': target_sha,
            'source': src,
        })
    return rows


def copy_ota_ui_story_asset_bindings(game: str) -> Dict[str, Any]:
    """Install the pinned OTA production alias table into the candidate."""
    src = OTA_UI_STORY_BINDINGS_SOURCE
    if not os.path.isfile(src):
        raise RuntimeError('UI story binding source missing: ' + src)
    source_bytes = os.path.getsize(src)
    source_sha = sha256_file(src)
    if (source_bytes != OTA_UI_STORY_BINDINGS_BYTES or
            source_sha != OTA_UI_STORY_BINDINGS_SHA256):
        raise RuntimeError('UI story binding source pin mismatch: ' + src)
    dst = os.path.join(game, OTA_UI_STORY_BINDINGS_TARGET)
    if os.path.exists(dst):
        target_bytes = os.path.getsize(dst)
        target_sha = sha256_file(dst)
        if target_bytes == source_bytes and target_sha == source_sha:
            pass
        elif ((target_bytes == OTA_UI_STORY_BINDINGS_PREV_BYTES and
               target_sha == OTA_UI_STORY_BINDINGS_PREV_SHA256) or
              (target_bytes == OTA_UI_STORY_BINDINGS_LEGACY_BYTES and
               target_sha == OTA_UI_STORY_BINDINGS_LEGACY_SHA256)):
            shutil.copy2(src, dst)
        else:
            raise RuntimeError('UI story binding target already differs: ' + dst)
    else:
        shutil.copy2(src, dst)
    target_bytes = os.path.getsize(dst)
    target_sha = sha256_file(dst)
    if target_bytes != source_bytes or target_sha != source_sha:
        raise RuntimeError('UI story binding copy mismatch: ' + dst)
    with open(src, 'r', encoding='utf-8', newline='') as handle:
        entries = handle.read().count('OTAUIStoryAssetBindings[')
    return {
        'source': src,
        'target': dst,
        'runtime_path': OTA_UI_STORY_BINDINGS_TARGET,
        'entries': entries,
        'bytes': target_bytes,
        'sha256': target_sha,
    }


def patch_ui_story_asset_candidates(asset_path: str) -> Dict[str, Any]:
    """Add the static source-backed alias lookup after existing candidates."""
    with open(asset_path, 'r', encoding='utf-8', newline='') as handle:
        text = handle.read()
    before = sha256_file(asset_path)
    bound_lines = [
        '\tvar bound = void;',
        '\ttry { bound = OTAUIStoryAssetBindingResolve(p); } catch(e) { bound = void; }',
        '\tif(bound !== void && bound !== null && ("" + bound) != "") out.push("" + bound);',
    ]
    bound_block = '\n'.join(bound_lines)
    if '\r\n' in text:
        bound_block = bound_block.replace('\n', '\r\n')
    if 'OTAUIStoryAssetBindingResolve(p)' in text:
        if (all(line in text for line in bound_lines) and
                before == OTA_UI_ASSET_PATCHED_SHA256):
            return {'status': 'already_present', 'sha256_before': before,
                    'sha256_after': before}
        raise RuntimeError('UI story binding candidate patch is partial')
    if before != OTA_UI_ASSET_BASE_SHA256:
        raise RuntimeError('UI asset source base SHA mismatch: ' + before)
    anchor = '\tif(UIAssetDirNorm != "") out.push(UIAssetDirNorm + p);  // ③ -assetdir 绝对路径'
    if text.count(anchor) != 1:
        raise RuntimeError('UI asset candidate insertion anchor count != 1')
    newline = '\r\n' if '\r\n' in text else '\n'
    text = text.replace(anchor, anchor + newline + bound_block, 1)
    with open(asset_path, 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)
    after = sha256_file(asset_path)
    if (after != OTA_UI_ASSET_PATCHED_SHA256 or
            'OTAUIStoryAssetBindingResolve(p)' not in text):
        raise RuntimeError('UI asset candidate patch was not installed')
    return {'status': 'inserted', 'sha256_before': before,
            'sha256_after': after}


def patch_ui_story_asset_startup(startup_path: str) -> Dict[str, Any]:
    """Load the alias resolver before ui_asset.tjs in the existing startup."""
    with open(startup_path, 'r', encoding='utf-8', newline='') as handle:
        text = handle.read()
    before = sha256_file(startup_path)
    call = 'if(!uiExec("ota_ui_story_asset_bindings.tjs")) uiBootOK = false;'
    if call in text:
        if text.count(call) != 1:
            raise RuntimeError('UI story binding startup call duplicated')
        return {'status': 'already_present', 'sha256_before': before,
                'sha256_after': before}
    theme = 'if(!uiExec("ui_theme.tjs"))       uiBootOK = false;'
    asset = 'if(!uiExec("ui_asset.tjs"))       uiBootOK = false;'
    if text.count(theme) != 1 or text.count(asset) != 1:
        raise RuntimeError('UI story binding startup anchors are not unique')
    if text.find(theme) >= text.find(asset):
        raise RuntimeError('UI story binding startup order is reversed')
    newline = '\r\n' if '\r\n' in text else '\n'
    text = text.replace(theme, theme + newline + call, 1)
    with open(startup_path, 'w', encoding='utf-8', newline='') as handle:
        handle.write(text)
    after = sha256_file(startup_path)
    if after == before or text.count(call) != 1:
        raise RuntimeError('UI story binding startup patch was not installed')
    return {'status': 'inserted', 'sha256_before': before,
            'sha256_after': after}


def patch_ota_production_config(config_path: str) -> Dict[str, Any]:
    """Attach 134/135/137 to the normal branch and optional probe branch.

    The 135 provider is loaded by ota_bitmap_layer_install.tjs after the
    bitmap-source adapter.  The voice support module is the existing G
    ui_audio.tjs copied into the candidate; startup loads it before ota_config.
    """
    with open(config_path, 'r', encoding='utf-8', newline='') as f:
        text = f.read()
    before = sha256_file(config_path)
    newline = '\r\n' if '\r\n' in text else '\n'
    source_map_calls = [
        "Scripts.execStorage('ota_scene_state_native.tjs');",
        'OTAStateInstall();',
        'if (OTASceneEnsureBankProjection() != 1)',
        'if (OTAStateInstallBankWord() != 1)',
    ]
    source_map_guard_lines = [
        "        Scripts.execStorage('ota_scene_state_native.tjs');",
        '        OTAStateInstall();',
        '        if (OTASceneEnsureBankProjection() != 1)',
        "            throw new global.Exception('OTA_SCENE_DECLARATION_BANK_NOT_READY');",
        '        if (OTAStateInstallBankWord() != 1)',
        "            throw new global.Exception('OTA_STATE_BANK_WORD_NOT_INSTALLED');",
    ]
    source_map_anchor = "Scripts.execStorage('ota_scene_continuation_native.tjs');"
    source_map_counts = [text.count(call) for call in source_map_guard_lines]
    if source_map_counts == [1] * len(source_map_guard_lines):
        source_map_positions = [text.find(call) for call in source_map_calls]
        source_map_anchor_at = text.find(source_map_anchor)
        continuation_install_at = text.find('OTAContInstall();')
        if (source_map_positions != sorted(source_map_positions) or
                source_map_anchor_at < 0 or
                source_map_positions[-1] > source_map_anchor_at or
                source_map_positions[-1] > continuation_install_at):
            raise RuntimeError('normal source-map install order is inconsistent')
        source_map_status = 'already_present'
    elif any(source_map_counts):
        raise RuntimeError('normal source-map install list is partial')
    else:
        if (text.count(source_map_anchor) != 1 or
                text.count('OTAContInstall();') != 1):
            raise RuntimeError('normal continuation install anchor count != 1')
        idx = text.find(source_map_anchor)
        line_start = text.rfind('\n', 0, idx) + 1
        indent = text[line_start:idx]
        if indent != '        ':
            raise RuntimeError('unexpected continuation anchor indentation')
        source_map_guard_block = newline.join(source_map_guard_lines)
        insert = source_map_guard_block + newline
        text = text[:line_start] + insert + text[line_start:]
        source_map_status = 'inserted'

    probe_calls = [
        "OTAProbeLoad('ota_object_effects_install.tjs');",
        "OTAProbeLoad('ota_bitmap_layer_install.tjs');",
        "OTAProbeLoad('ota_voice_name_native.tjs');",
        "OTAProbeLoad('ota_voice_name_adapter.tjs');",
        "OTAProbeLoad('ota_scene_control_family_native.tjs');",
        "OTAProbeLoad('ota_scene_control_family_adapter.tjs');",
        "OTAProbeLoad('ota_object_presentation_family_native.tjs');",
        "OTAProbeLoad('ota_object_presentation_family_adapter.tjs');",
    ]
    normal_calls = [
        "Scripts.execStorage('ota_remaining_presentation_native.tjs');",
        "Scripts.execStorage('ota_remaining_presentation_adapter.tjs');",
        "Scripts.execStorage('ota_object_effects_install.tjs');",
        "Scripts.execStorage('ota_bitmap_layer_install.tjs');",
        "Scripts.execStorage('ota_voice_name_native.tjs');",
        "Scripts.execStorage('ota_voice_name_adapter.tjs');",
        "Scripts.execStorage('ota_scene_control_family_native.tjs');",
        "Scripts.execStorage('ota_scene_control_family_adapter.tjs');",
        "Scripts.execStorage('ota_object_presentation_family_native.tjs');",
        "Scripts.execStorage('ota_object_presentation_family_adapter.tjs');",
    ]

    probe_result: Dict[str, Any] = {
        'status': 'source_has_no_probe_branch',
        'anchor': "OTAProbeCall('OTAStateInstallBankWord');",
        'load_order': probe_calls,
    }
    if 'OTAProbeFlag' in text:
        probe_anchor = probe_result['anchor']
        counts = [text.count(call) for call in probe_calls]
        if counts == [1] * len(probe_calls):
            positions = [text.find(call) for call in probe_calls]
            anchor_at = text.find(probe_anchor)
            if anchor_at < 0 or positions != sorted(positions) or positions[0] < anchor_at:
                raise RuntimeError('probe family install order is inconsistent')
            probe_result['status'] = 'already_present'
        elif any(counts):
            raise RuntimeError('probe family install list is partial')
        else:
            if text.count(probe_anchor) != 1:
                raise RuntimeError('probe state anchor count != 1')
            idx = text.find(probe_anchor)
            line_start = text.rfind('\n', 0, idx) + 1
            line_end = text.find('\n', idx)
            if line_end < 0:
                raise RuntimeError('probe state anchor line has no newline')
            indent = text[line_start:idx]
            if indent.strip():
                raise RuntimeError('unexpected probe anchor indentation')
            insert = ''.join(indent + call + newline for call in probe_calls)
            text = text[:line_end + 1] + insert + text[line_end + 1:]
            probe_result['status'] = 'inserted'

    normal_anchor = "Scripts.execStorage('ota_cold_declaration_bank_data.tjs');"
    counts = [text.count(call) for call in normal_calls]
    if counts == [1] * len(normal_calls):
        positions = [text.find(call) for call in normal_calls]
        anchor_at = text.find(normal_anchor)
        if (anchor_at < 0 or positions != sorted(positions) or
                positions[-1] > anchor_at):
            raise RuntimeError('normal family install order is inconsistent')
        normal_status = 'already_present'
    elif any(counts):
        raise RuntimeError('normal family install list is partial')
    else:
        if text.count(normal_anchor) != 1:
            raise RuntimeError('normal cold-bank anchor count != 1')
        idx = text.find(normal_anchor)
        line_start = text.rfind('\n', 0, idx) + 1
        indent = text[line_start:idx]
        if indent.strip():
            raise RuntimeError('unexpected normal anchor indentation')
        insert = ''.join(indent + call + newline for call in normal_calls)
        text = text[:line_start] + insert + text[line_start:]
        normal_status = 'inserted'

    # Application ABI family: 0x418920/0x418930/0x4247A0, proven app+0x9C0
    # null-identity results with typed non-null gaps, and typed observed
    # app+0x14C finish/dispose gaps. Declared 0x42C820 stays unclaimed.
    app_probe_calls = [
        "OTAProbeLoad('ota_app9c0_receiver_native.tjs');",
        "OTAProbeLoad('ota_as_vm_sound_native.tjs');",
        "OTAProbeLoad('ota_application_abi_native.tjs');",
        "OTAProbeLoad('ota_application_abi_adapter.tjs');",
        "OTAProbeCall('OTAApplicationAbiAdapterInstall');",
    ]
    app_normal_calls = [
        "Scripts.execStorage('ota_app9c0_receiver_native.tjs');",
        "Scripts.execStorage('ota_as_vm_sound_native.tjs');",
        "Scripts.execStorage('ota_application_abi_native.tjs');",
        "Scripts.execStorage('ota_application_abi_adapter.tjs');",
        "OTAApplicationAbiAdapterInstall();",
    ]
    app_result: Dict[str, Any] = {'probe': 'source_has_no_probe_branch',
                                  'normal': ''}
    branches = [('normal', "Scripts.execStorage('ota_object_presentation_family_adapter.tjs');",
                 app_normal_calls)]
    if 'OTAProbeFlag' in text:
        branches.insert(0, ('probe',
                            "OTAProbeLoad('ota_object_presentation_family_adapter.tjs');",
                            app_probe_calls))
    for label, anchor, calls in branches:
        present = [text.count(call) for call in calls]
        if present == [1] * len(calls):
            app_result[label] = 'already_present'
            continue
        if any(present):
            raise RuntimeError('application ABI install list is partial: ' + label)
        if text.count(anchor) != 1:
            raise RuntimeError('application ABI anchor count != 1: ' + label)
        idx = text.find(anchor)
        line_end = text.find('\n', idx)
        if line_end < 0:
            raise RuntimeError('application ABI anchor has no newline: ' + label)
        insert = ''.join('        ' + call + newline for call in calls)
        text = text[:line_end + 1] + insert + text[line_end + 1:]
        app_result[label] = 'inserted'

    # UIStoryWin selector string-table family: 0x41A210/0x41A230/0x41A250 and
    # the five declared sibling wrappers.  The native module is independent of
    # the app ABI; the adapter verifies its exported surface at boot.
    selector_probe_calls = [
        "OTAProbeLoad('ota_uistorywin_selector_native.tjs');",
        "OTAProbeLoad('ota_uistorywin_selector_adapter.tjs');",
        "OTAProbeCall('OTAUiStorySelectorAdapterInstall');",
    ]
    selector_normal_calls = [
        "Scripts.execStorage('ota_uistorywin_selector_native.tjs');",
        "Scripts.execStorage('ota_uistorywin_selector_adapter.tjs');",
        "OTAUiStorySelectorAdapterInstall();",
    ]
    selector_result: Dict[str, Any] = {'probe': 'source_has_no_probe_branch',
                                       'normal': ''}
    selector_branches = [
        ('normal', "OTAApplicationAbiAdapterInstall();", selector_normal_calls),
        ('probe', "OTAProbeCall('OTAApplicationAbiAdapterInstall');",
         selector_probe_calls),
    ]
    for label, anchor, calls in selector_branches:
        present = [text.count(call) for call in calls]
        if present == [1] * len(calls):
            selector_result[label] = 'already_present'
            continue
        if any(present):
            raise RuntimeError('UIStory selector install list is partial: ' + label)
        if text.count(anchor) != 1:
            raise RuntimeError('UIStory selector anchor count != 1: ' + label)
        idx = text.find(anchor)
        line_end = text.find('\n', idx)
        if line_end < 0:
            raise RuntimeError('UIStory selector anchor has no newline: ' + label)
        insert = ''.join('        ' + call + newline for call in calls)
        text = text[:line_end + 1] + insert + text[line_end + 1:]
        selector_result[label] = 'inserted'

    with open(config_path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return {
        'path': config_path,
        'sha256_before': before,
        'sha256_after': sha256_file(config_path),
        'source_map': {
            'status': source_map_status,
            'anchor': source_map_anchor,
            'load_order': source_map_calls,
        },
        'probe': probe_result,
        'application_abi': app_result,
        'uistory_selector': selector_result,
        'normal': {
            'status': normal_status,
            'anchor': normal_anchor,
            'load_order': normal_calls,
        },
        'raster_install': [
            'ota_bitmap_source_adapter.tjs',
            'ota_raster_cross_native.tjs',
            'ota_raster_cross_adapter.tjs',
        ],
        'voice_support': 'G ui_audio.tjs is packaged and loaded by startup before ota_config.tjs',
        'line_count': len(text.splitlines()),
    }


def build_audio_completion_from_55() -> Dict[str, Any]:
    """Fresh batch-58 normal candidate on the verified 55/53 assembly.

    The 55 game tree is copied by the existing safe materializer: code/fonts/
    two-scene data are copied, while the multi-GB shared asset containers are
    recreated as junctions.  No H/55/53/G file is modified.  No process is
    started.
    """
    base = os.path.abspath(AUDIO_COMPLETION_BASE)
    base_game = os.path.join(base, 'game')
    base_runtime = os.path.join(base, 'runtime')
    if not os.path.isdir(base_game) or not os.path.isdir(base_runtime):
        raise RuntimeError('55 base candidate missing: ' + base)
    dout = os.path.abspath(AUDIO_COMPLETION_D_ROOT)
    expected_root = os.path.abspath('D:\\E盘暂存\\codex借用\\临时')
    if os.path.commonpath([dout, expected_root]) != expected_root:
        raise RuntimeError('batch root escaped D borrow root: ' + dout)
    if os.path.exists(dout):
        raise RuntimeError('batch root exists; refusing to overwrite history: ' +
                           dout)

    base_modules = {}
    for name, expected in AUDIO_COMPLETION_EXPECTED.items():
        path = os.path.join(base_game, name)
        if not os.path.isfile(path):
            raise RuntimeError('55 base module missing: ' + name)
        actual = sha256_file(path)
        if actual != expected:
            raise RuntimeError('55 base module sha mismatch: %s %s != %s' %
                               (name, actual, expected))
        base_modules[name] = {
            'bytes': os.path.getsize(path), 'sha256': actual}

    candidate = os.path.join(dout, 'candidate')
    os.makedirs(candidate)
    game = os.path.join(candidate, 'game')
    runtime = os.path.join(candidate, 'runtime')
    h35 = load_module(H35_RUNNER, 'ota_completion_materializer')
    materialized = h35._materialize_game(base_game, game)
    shutil.copytree(base_runtime, runtime)
    for name in ('start.cmd',):
        src = os.path.join(base, name)
        if not os.path.isfile(src):
            raise RuntimeError('55 base start script missing: ' + name)
        shutil.copy2(src, os.path.join(candidate, name))

    config_path = os.path.join(game, 'ota_config.tjs')
    completion = install_audio_completion(game, config_path)
    for name in AUDIO_COMPLETION_EXPECTED:
        actual = sha256_file(os.path.join(game, name))
        if actual != AUDIO_COMPLETION_EXPECTED[name]:
            raise RuntimeError('assembled base module changed: ' + name)
    ota_modules = install_ota_production_modules(game)
    ota_assets = copy_ota_production_assets(game)
    ota_continuation_scenes = copy_ota_continuation_scene_data(game)
    ota_ui_story_bindings = copy_ota_ui_story_asset_bindings(game)
    ui_asset_binding = patch_ui_story_asset_candidates(
        os.path.join(game, 'ui_asset.tjs'))
    ui_startup_binding = patch_ui_story_asset_startup(
        os.path.join(game, 'startup.tjs'))
    ota_config = patch_ota_production_config(config_path)
    ota_config['base_sha256_before_audio_completion'] = completion['config']['sha256_before']
    completion['config']['sha256_after_completion_stage'] = completion['config']['sha256_after']
    completion['config']['sha256_after'] = ota_config['sha256_after']
    completion['config']['line_count'] = ota_config['line_count']

    runtime_exe = os.path.join(runtime, 'tvpwin32.exe')
    junction_rows = []
    for row in materialized.get('junctions', []):
        target = row.get('target', '')
        junction_rows.append({
            'name': row.get('name', ''),
            'target': target,
            'target_exists': os.path.isdir(target),
        })
    if not all(row['target_exists'] for row in junction_rows):
        raise RuntimeError('a recreated junction target does not exist')

    with open(os.path.join(candidate, 'README_OTA.txt'), 'w',
              encoding='ascii', newline='\r\n') as f:
        f.write(
            'OTA normal assembly 58 (2026-11-02)\r\n'
            'Base: 55 candidate (39E two scenes + 49 audio + 55 op119 + '
            '53 op99/100)\r\n'
            'Added: ota_audio_completion_native.tjs + adapter '
            '(op113 fade/stop + completion wait)\r\n'
            'Added production families: 134 noise/snow, 135 raster/cross, '
            '137 voice-name, with six PNGs and four catalogued OGGs\r\n'
            'Install: UIAudio -> core actions/audio -> completion -> '
            'presentation -> effects -> bitmap/raster -> voice-name\r\n'
            'Normal: start.cmd (manual; autoscene disabled); STATIC BUILD '
            'ONLY, NOT RUN.\r\n')

    info = {
        'schema': 'ota-audio-completion-production-build/58',
        'batch': 58,
        'issue': 'ISSUE-20261011-02',
        'generated_at': _utc_now(),
        'root': dout,
        'candidate': candidate,
        'game': game,
        'runtime': runtime,
        'normal_entry': os.path.join(candidate, 'start.cmd'),
        'auto_entry': None,
        'base_candidate': base,
        'base_modules': base_modules,
        'completion': completion,
        'ota_production': {
            'schema': 'ota-family-production-inventory/1',
            'modules': ota_modules,
            'resources': ota_assets,
            'normal_continuation_scenes': ota_continuation_scenes,
            'ui_story_bindings': ota_ui_story_bindings,
            'ui_asset_candidate_patch': ui_asset_binding,
            'ui_startup_load_order': ui_startup_binding,
            'expression_bank': {
                'normal_init_order': [
                    'ota_scene_state_native.tjs',
                    'OTAStateInstall()',
                    'OTASceneEnsureBankProjection()',
                    'OTAStateInstallBankWord()',
                    'ota_scene_continuation_native.tjs',
                ],
                'group2_index0': 'typed_gap; no 53_1 entry without OTA bank identity/lifecycle evidence',
                'world_init_expression_relocs': 'not runtime-observed; no OTA identity inferred',
            },
            'config': ota_config,
            'excluded': {
                '136': 'No real Bind/dual-host/peer/child/effect production contract is available.',
            },
        },
        'materialized': materialized,
        'junction_count': len(junction_rows),
        'junctions': junction_rows,
        'runtime_exe': {
            'bytes': os.path.getsize(runtime_exe),
            'sha256': sha256_file(runtime_exe),
        },
        'config': completion['config'],
        'no_run': True,
        'runtime_launched': False,
        'sound_launched': False,
    }
    info['disk'] = _tree_bytes(dout)
    write_json(os.path.join(dout, 'metadata', 'build.json'), info)
    return info


def build_continuation_from_39d() -> None:
    """G adapter for frozen 39E two-scene continuation assembly."""
    import importlib.util as _ilu
    h39e = os.path.join(str(ROOT), '子代理工作区', 'ISSUE-20261011-02',
                        'dispatch-20261031-node5-ota-scene-continuity')
    spec = _ilu.spec_from_file_location('h39e_build_g', os.path.join(h39e, 'build_candidate.py'))
    if spec is None or spec.loader is None:
        raise RuntimeError('39E build helper missing')
    m = _ilu.module_from_spec(spec)
    spec.loader.exec_module(m)
    dout = r'D:\E盘暂存\codex借用\临时\ota-shared-se-family-production-20261101-55'
    base = r'D:\E盘暂存\codex借用\临时\ota-first-scene-production-integration-20261031-39\candidate'
    m.D_ROOT = dout
    m.CANDIDATE = os.path.join(dout, 'candidate')
    m.VERIFY = os.path.join(dout, 'verify-run')
    m.OLD_GAME = os.path.join(base, 'game')
    m.OLD_RUNTIME = os.path.join(base, 'runtime')
    m.BUNDLE_13_4G = r'D:\E盘暂存\codex借用\ISSUE-20261011-02\dispatch-20261031-node5-ota-scene-continuity\native-work\13_4g_bundle\r_scene_bundle_data.tjs'
    m.SCENE_13_4G = os.path.join(
        str(ROOT), '子代理工作区', 'ISSUE-20261011-02',
        'dispatch-20261031-node5-ota-k11', 'candidate', 'game', 'story',
        'scene_ota_13_4g.tjs')
    m.TJS_COPY = [
        ('ota_first_scene_actions_native.tjs', os.path.join(OTA, 'ota_first_scene_actions_native.tjs')),
        ('ota_scene_continuation_native.tjs', os.path.join(OTA, 'ota_scene_continuation_native.tjs')),
    ]
    os.makedirs(dout, exist_ok=True)
    m.build()
    game = os.path.join(m.CANDIDATE, 'game')
    shutil.copy2(os.path.join(OTA, 'ota_scene_audio_native.tjs'),
                 os.path.join(game, 'ota_scene_audio_native.tjs'))
    cfg = os.path.join(game, 'ota_config.tjs')
    text = open(cfg, 'r', encoding='utf-8').read()
    if 'OTAAudioInstall' not in text:
        text = text.replace('OTAContInstall();',
                            "OTAContInstall();\nScripts.execStorage('ota_scene_audio_native.tjs');\nOTAAudioInstall();", 1)
        open(cfg, 'w', encoding='utf-8', newline='\n').write(text)
    for _n in ('ota_extended_actions_native.tjs', 'ota_extended_actions_adapter.tjs',
               'ota_extended_audio_native.tjs', 'ota_extended_audio_adapter.tjs'):
        shutil.copy2(os.path.join(OTA, _n), os.path.join(game, _n))
    text = open(cfg, 'r', encoding='utf-8').read()
    if 'ota_extended_actions_adapter.tjs' not in text:
        text = text.replace("OTAAudioInstall();",
                            "OTAAudioInstall();\nScripts.execStorage('ota_extended_audio_native.tjs');\nScripts.execStorage('ota_extended_audio_adapter.tjs');\nScripts.execStorage('ota_extended_actions_native.tjs');\nScripts.execStorage('ota_extended_actions_adapter.tjs');", 1)
        open(cfg, 'w', encoding='utf-8', newline='\n').write(text)
    audio_link = os.path.join(game, 'audio_assets_ota')
    audio_target = os.path.join(str(ROOT), '临时', 'k09-real-first-scene-assembly-20261031-complete-g0-19', 'game', 'audio_assets')
    if not os.path.exists(audio_link):
        subprocess.run(['cmd', '/c', 'mklink', '/J', audio_link, audio_target], check=True)
    write_json(os.path.join(dout, 'g-build.json'), {
        'ok': 1, 'base': base, 'candidate': m.CANDIDATE,
        'bundle_13_4g': m.BUNDLE_13_4G,
    })


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(description='H39B effect candidate builder')
    ap.add_argument('--build-only', action='store_true')
    ap.add_argument('--run-only', action='store_true')
    ap.add_argument('--first-scene', action='store_true')
    ap.add_argument('--continuation', action='store_true')
    ap.add_argument('--audio-completion', action='store_true')
    ap.add_argument('--timeout', type=int, default=25)
    args = ap.parse_args(argv)
    try:
        if args.audio_completion:
            info = build_audio_completion_from_55()
            print('[completion58] built: %s' % info['candidate'])
            print('[completion58] normal: %s' % info['normal_entry'])
            print('[completion58] no_run=%s disk_bytes=%d' %
                  (info['no_run'], info['disk']['bytes']))
            return 0
        if args.run_only:
            build_info = json.load(open(os.path.join(CANDIDATE, 'build.json'),
                                        encoding='utf-8'))
        else:
            build_info = build()
            if args.first_scene:
                build_first_scene_from_c()
                print('[h39b] first-scene built from G C candidate')
                return 0
            if args.continuation:
                build_continuation_from_39d()
                print('[h39b] continuation built from G 39D candidate')
                return 0
            if args.build_only:
                print('[h39b] built: %s' % CANDIDATE)
                return 0
        run_info = run(args.timeout)
        verifier = load_module(os.path.join(ROOT, '子代理工作区', 'ISSUE-20261011-02', 'dispatch-20261031-node5-ota-renderer-transition', 'verify_transition_group.py'),
                               'ota_h39c_verifier')
        verification = verifier.verify(
            VERIFY, CANDIDATE, os.path.join(ROOT, '临时', 'ota-transition-production-integration-20261031-34', 'transition-verification.json'))
        nxt = (verification.get('next') or {}).get('status') or {}
        print('[h39b] run terminal=%s offset=%s opcode=%s h35h_ok=%s'
              % ((run_info.get('status') or {}).get('terminal'),
                 (run_info.get('status') or {}).get('offset'),
                 (run_info.get('status') or {}).get('opcode'),
                 run_info.get('ok')))
        print('[h39b] op48=%s next=%s/%s verifier_ok=%s'
              % (verification.get('op48', {}).get('ret'), nxt.get('offset'),
                 nxt.get('opcode'), verification.get('ok')))
        print('[h39b] verification=%s' % os.path.join(HERE, 'verification.json'))
        return 0 if verification.get('ok') else 3
    except Exception as exc:
        print('[h39b][FATAL] type=%s detail=%s'
              % (type(exc).__name__, str(exc)[:500]), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
