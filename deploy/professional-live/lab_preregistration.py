"""The sealed preregistration (O3-M, final version 2): the one the packaged Attack Lab binds its records to.

The runtime ships the preregistered content itself, not just a hash: ``current()`` recomputes the digest and
returns nothing when content and pin disagree, and the Attack Lab then refuses to run. Research tests pin this
copy to research/validation/preregistration.py (content, digest, id and status), so the two cannot drift.

STATUS is the preregistration's own status. ``sealed`` is derived from it and is True only for ``final``:
a draft can never be presented as sealed. SEAL repeats the time, source commit and hash of the seal record
(research/validation/seals); a final status without a complete SEAL is not served. Any change needs a new version.
"""

import hashlib
import json
import re

SEALED_STATUS = "final"
ID = "agnobet-lab-preregistration-v1/final-2"
STATUS = "final"
SHA256 = "dec47a5412abed3b9555cc206c65cf10855e01ac3eedcb19aa893e46f60df4a9"
SEAL = {"sealedAtUtc": "2026-12-22T09:09:45Z",
        "sourceCommit": "338626f8c492dabc367591214151e95da976ed04",
        "recordSha256": "aa6f60308c8e1ceed02daa5a9e530ed721807678e86f32fd68fc9c9db3734ed9"}
PAYLOAD = {'schema': 'agnobet-lab-preregistration-v1',
           'version': 2,
           'basedOnDraft': {'version': 4, 'sha256': '35ed8e48d2da6d0b7737f5385515153b257bb5c0414a89b06264aa06e76c7de9'},
           'supersedes': {'id': 'agnobet-lab-preregistration-v1/final-1',
                          'sha256': '48df655648d11afdef7919a63b347102c3d4a3f3beeb486714899cc038c71f02',
                          'recordSha256': '8413e350b2b17c1825012abbf0f765ce80d9728a152e6e8404b2a669b7b14110'},
           'targets': {'recall_min': 0.9,
                       'precision_min': 0.9,
                       'f1_min': 0.9,
                       'negative_control_false_alarm_max': 0.05,
                       'median_end_to_end_latency_max_seconds': 15.0,
                       'min_positive_units_per_class': 30,
                       'min_negative_units_per_class': 30,
                       'min_independent_session_groups': 2,
                       'evidence_integrity': 1.0},
           'gate': {'label_source': 'independent',
                    'min_positive_units': 30,
                    'min_negative_units': 30,
                    'min_independent_captures': 2},
           'rule': 'ci95_bound',
           'groupShareFactor': 0.666667,
           'groupRuleCovers': ['recall', 'precision', 'f1', 'false_alarm'],
           'dependenceIcc': 0.02,
           'decisionValues': 'unrounded',
           'groupDefinition': 'process_session_separated_by_application_restart',
           'dependenceIccBasis': 'planning_assumption_not_measured',
           'plannedSessionGroups': 6,
           'plannedScenarios': ['attack_lab/syn_flood', 'attack_lab/udp_flood', 'attack_lab/ddos', 'attack_lab/normal'],
           'subclassScenarios': {'dos': ['attack_lab/syn_flood', 'attack_lab/udp_flood']},
           'subclassShareMin': 0.333333,
           'negativeCoverageMin': 0.9,
           'latencyValidity': {'same_host': True,
                               'browser_tab_visible': True,
                               'visible_since_at_or_before_alert_persisted': True,
                               'no_wall_clock_step': True,
                               'max_utc_monotonic_disagreement_seconds': 0.05},
           'study': {'units': 180,
                     'unitsPerSession': [{'syn_flood': 3, 'udp_flood': 4, 'ddos': 7, 'normal': 16},
                                         {'syn_flood': 4, 'udp_flood': 3, 'ddos': 7, 'normal': 16},
                                         {'syn_flood': 3, 'udp_flood': 4, 'ddos': 7, 'normal': 16},
                                         {'syn_flood': 4, 'udp_flood': 3, 'ddos': 7, 'normal': 16},
                                         {'syn_flood': 3, 'udp_flood': 4, 'ddos': 7, 'normal': 16},
                                         {'syn_flood': 4, 'udp_flood': 3, 'ddos': 7, 'normal': 16}],
                     'sampleExtension': 'none',
                     'interimDecisions': 'none_no_stop_or_addition_based_on_results',
                     'studiesPerVersion': 1,
                     'neverStarted': {'definition': 'reference_generatorStarted_is_0_no_traffic_no_observation',
                                      'handling': 'same_slot_again_and_every_attempt_recorded',
                                      'maxAttemptsPerSlot': 3},
                     'technicallyInvalid': {'definition': 'decided_without_the_detector_output',
                                            'reasons': ['generator_aborted', 'generator_cancelled', 'no_captured_packets',
                                                        'reference_missing_or_unusable',
                                                        'record_identity_or_session_mismatch'],
                                            'handling': 'slot_stays_invalid_not_repeated_not_replaced'},
                     'detectorFailure': {'definition': 'completed_traffic_with_captured_packets_and_a_wrong_or_missing_decision',
                                         'reasons': ['miss', 'wrong_class', 'abstention_on_an_attack', 'false_alarm',
                                                     'detector_output_missing_or_unreadable_after_completed_traffic'],
                                         'handling': 'counted_never_repeated_never_excluded'},
                     'unlistedCause': 'detector_failure',
                     'incompleteStudy': 'NOT_EVALUABLE_unless_the_targets_are_already_out_of_reach',
                     'orderDeviation': 'NOT_EVALUABLE_and_the_runs_outside_the_order_are_reported',
                     'declaredAndCommittedBeforeTheFirstRun': ['preregistration_sha256', 'package_sha256',
                                                               'new_empty_profile'],
                     'orderMethod': 'ascending_sha256_of_seed|session_index|scenario|copy_index',
                     'orderSeed': 'agnobet-lab-preregistration-v1/final-2/order',
                     'schedule': [['udp_flood', 'normal', 'ddos', 'normal', 'normal', 'normal', 'normal', 'normal', 'normal',
                                   'udp_flood', 'normal', 'syn_flood', 'normal', 'syn_flood', 'normal', 'normal', 'ddos',
                                   'ddos', 'syn_flood', 'udp_flood', 'normal', 'normal', 'normal', 'ddos', 'ddos',
                                   'udp_flood', 'normal', 'ddos', 'normal', 'ddos'],
                                  ['syn_flood', 'udp_flood', 'normal', 'ddos', 'ddos', 'normal', 'syn_flood', 'normal',
                                   'normal', 'normal', 'ddos', 'normal', 'ddos', 'normal', 'ddos', 'ddos', 'normal', 'normal',
                                   'ddos', 'udp_flood', 'normal', 'syn_flood', 'normal', 'normal', 'syn_flood', 'normal',
                                   'normal', 'udp_flood', 'normal', 'normal'],
                                  ['ddos', 'ddos', 'normal', 'normal', 'normal', 'syn_flood', 'syn_flood', 'ddos',
                                   'udp_flood', 'normal', 'ddos', 'normal', 'normal', 'udp_flood', 'normal', 'normal',
                                   'normal', 'normal', 'normal', 'syn_flood', 'udp_flood', 'ddos', 'normal', 'udp_flood',
                                   'ddos', 'ddos', 'normal', 'normal', 'normal', 'normal'],
                                  ['normal', 'syn_flood', 'normal', 'normal', 'normal', 'ddos', 'udp_flood', 'normal',
                                   'syn_flood', 'ddos', 'normal', 'normal', 'normal', 'normal', 'ddos', 'ddos', 'ddos',
                                   'ddos', 'syn_flood', 'udp_flood', 'normal', 'normal', 'ddos', 'udp_flood', 'normal',
                                   'normal', 'normal', 'normal', 'normal', 'syn_flood'],
                                  ['udp_flood', 'normal', 'normal', 'ddos', 'syn_flood', 'normal', 'udp_flood', 'normal',
                                   'udp_flood', 'normal', 'ddos', 'ddos', 'normal', 'ddos', 'udp_flood', 'ddos', 'normal',
                                   'normal', 'normal', 'normal', 'normal', 'normal', 'normal', 'ddos', 'syn_flood', 'normal',
                                   'normal', 'syn_flood', 'normal', 'ddos'],
                                  ['normal', 'ddos', 'normal', 'normal', 'normal', 'syn_flood', 'normal', 'syn_flood',
                                   'normal', 'syn_flood', 'normal', 'normal', 'syn_flood', 'normal', 'normal', 'normal',
                                   'normal', 'ddos', 'ddos', 'ddos', 'ddos', 'ddos', 'udp_flood', 'udp_flood', 'normal',
                                   'udp_flood', 'normal', 'normal', 'ddos', 'normal']]}}
_HEX64 = re.compile(r"^[0-9a-f]{64}$")
_SEAL = {"sealedAtUtc": re.compile(r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$"), "sourceCommit": re.compile(r"^[0-9a-f]{40}$"),
         "recordSha256": _HEX64}


def valid_digest(value) -> bool:
    """A real digest: 64 hex characters and not the all-zero "unregistered" marker."""
    return isinstance(value, str) and bool(_HEX64.match(value)) and value != "0" * 64


def current() -> dict | None:
    """The verified preregistration, or None when content and digest, or status and seal, do not match."""
    actual = hashlib.sha256(json.dumps(PAYLOAD, sort_keys=True, separators=(",", ":"),
                                       allow_nan=False).encode()).hexdigest()
    if actual != SHA256:
        return None
    if STATUS == SEALED_STATUS and not all(p.match(str(SEAL.get(k))) for k, p in _SEAL.items()):
        return None
    return {"id": ID, "sha256": SHA256, "status": STATUS, "sealed": STATUS == SEALED_STATUS}
