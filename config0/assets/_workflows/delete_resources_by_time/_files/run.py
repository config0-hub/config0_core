"""
# Copyright (C) 2025 Gary Leong <gary@config0.com>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""

from datetime import datetime

from config0_workflow_runtime.resource_record import recorded_teardown_timeout, state_pointer_key

# A recorded infrastructure teardown transports the row id, the schedule that
# created it, and the engine budget the create ran with (the row's
# mod_params.env_vars.BUILD_TIMEOUT, read by recorded_teardown_timeout) as the
# order's timeout, so the destroy never runs on a shorter clock than the create.
# The CLI reads the immutable execution asset, merged mod_params/destroy_params,
# and tfstate pointer from that QHost row. Passing an asset here would let caller
# state drift away from the exact version that created the resource.
_TEARDOWN_KEYS = ("_id", "schedule_id")


def _teardown_projection(resource):
    """Project one recorded resource to its immutable destroy request."""
    projected = {
        key: resource[key]
        for key in _TEARDOWN_KEYS
        if resource.get(key) is not None
    }
    if not projected.get("_id"):
        raise ValueError("state-backed resource teardown requires the recorded _id")
    schedule_id = projected.get("schedule_id")
    if not isinstance(schedule_id, str) or schedule_id in ("", "null", "None"):
        raise ValueError(
            f"resource {projected['_id']!r} has no schedule_id; "
            "destroy cannot mint its execution credentials"
        )
    timeout = recorded_teardown_timeout(resource)
    if timeout is not None:
        projected["timeout"] = timeout
    return projected


def _get_keep_resources(workflow):
    """Collect the _ids of resources the run_definition explicitly retains.

    Each keep entry is a match dict (provider / resource_type / name /
    hostname) applied per target schedule id; every matching record's _id
    joins the exclusion set. keep_resources arrives as a real list — no
    deserialization step.
    """
    if not workflow.get_attr("keep_resources"):
        return None

    _resource_ids = []

    for _keep_entry in workflow.keep_resources:
        for ref_schedule_id in workflow.to_list(workflow.ref_schedule_ids):
            match = dict(_keep_entry)
            match["ref_schedule_id"] = ref_schedule_id
            workflow.logger.debug(f"searching for keep resource {match}")
            resources = workflow.get_resource(**match, overlay_tfstate=False)
            if not resources:
                continue
            for resource in resources:
                workflow.logger.debug(f"keep resource id {resource['_id']}")
                _resource_ids.append(resource["_id"])

    workflow.logger.debug(f"keep resource ids {_resource_ids}")
    return _resource_ids


# saas-api's completion sweep reads the PR numbers off the pipeline rows for
# the gitops cleanup run, then drops them - the destroy never unrecords them.
# The per-run rows (attempt_group, fire_record, agent_result, run_store,
# run_output, and draft_pr's pull_request) pile up with every run; one
# unrecord order each would pass the CLI's 199-order batch limit, so the same
# sweep drops them by run_definition_id (CON-279).
_COMPLETION_SWEEP_RESOURCE_TYPES = (
    "pipeline", "pipeline_run",
    "attempt_group", "fire_record", "agent_result", "run_store", "run_output",
    "pull_request",
)


def _is_ssm_secret(resource):
    """True for a workflow.add_secret row that wrote an SSM parameter.

    The row has no state pointer, but its ``ssm_path`` names a parameter in
    the target account. Its removal deletes that parameter, so it is a
    recorded-row teardown (remove_resource by _id), not a record-only row.
    """
    return (resource.get("resource_type") == "secret"
            and resource.get("ssm_path") not in (None, "", "null", "None"))


def _is_connection_pointer(resource):
    """True for the schedule->aws_account connection pointer row.

    ``resource_type == "reference"`` with ``reference_target == "aws_account"``
    and ``_id == reference:<schedule_id>:aws_account:<name>`` (config0-saas-api
    build_connection_reference_row / target_account). Every order of the
    schedule resolves its target credentials through this row, so it must be
    unrecorded LAST - after every other record-only row of the schedule. Deleting
    it first 422s any sibling still resolving credentials ("No connection pointer
    ... found"; found live 2026-09-10, remove-run-definition of vpc-two-accounts). The
    saas-api client folds the builder's top-level fields into ``data`` and
    get_resource flattens them back, so ``reference_target`` reads top-level."""
    return (resource.get("resource_type") == "reference"
            and resource.get("reference_target") == "aws_account")


def _created_at_sort_key(resource):
    """Parse the rewrite resource row's authoritative creation timestamp."""
    return datetime.fromisoformat(resource["created_at"])


def _get_delete_resources(workflow, keep_resource_ids=None):
    """Gather EVERY matched row per target schedule id - no row left behind.

    Every matched row of every resource_type per schedule id is classified:

    - a row carrying a state pointer is real infrastructure → an
      execution-backed ``remove_resource`` teardown order;
    - a ``secret`` row that names an SSM parameter (``ssm_path``) → a
      ``remove_resource`` teardown order that deletes the parameter and the
      row. It runs after every infrastructure teardown (a terraform row's
      destroy reads its SSM parameter through ``ssm_name``) and before the
      record-only unrecords;
    - a record-only row (schedule_vars, job_vars, selectors, labels,
      reference, vars_set) has nothing to run. It is the destroy's own
      argument base and retry evidence (the addon destroy plan reads the
      install's ``schedule_vars`` row; a run_definition destroy re-reads its rows),
      so it must outlive a FAILED destroy. It is collected here and unrecorded
      LAST, after every teardown order has settled (defect 45: deleting them
      at order-emit time consumed the base before the first teardown order
      ran, so a failed destroy could never be retried). The SaaS
      ``run_complete`` by-run-definition sweep remains the primary backstop, gated on
      a COMPLETED destroy; the workflow's trailing unrecord is the second safety.

    Teardown candidates are deduplicated by _id and filtered by the keep
    exclusion, then split into the original's two tiers
    (``_main/run.py:37-89``):

    - the PARALLEL tier: rows flagged ``query_only`` or ``parent`` —
      independent resources torn down concurrently;
    - the SEQUENTIAL tier: everything else, in reverse ``created_at`` order
      (newest first). This is the dependency-safe removal order where
      resources depend on one another. A missing or invalid timestamp raises.

    Returns ``(parallel_requests, sequential_requests, secret_requests,
    record_only_requests)``. Every request carries its row's ``_id`` and
    ``schedule_id``. Secret and record-only requests are sorted by ``_id`` for
    a deterministic trailing step.
    """
    added_ids = []
    parallel_candidates = []
    sequential_candidates = []
    secret_candidates = []
    record_only_candidates = []
    matched_row_count = 0

    # A destroy enumerates the STORED rows: the teardown order carries the _id
    # and row schedule_id; the CLI reads the frozen state pointer off the row.
    # Never overlay here - a read-time overlay aborts the whole list on any
    # row whose artifacts it cannot reach, and then nothing can be torn down.
    for ref_schedule_id in workflow.to_list(workflow.ref_schedule_ids):
        _resources = workflow.get_resource(ref_schedule_id=ref_schedule_id,
                                           overlay_tfstate=False)

        if not _resources:
            continue

        matched_row_count += len(_resources)
        for _resource in _resources:
            _id = _resource.get("_id")
            if _id in added_ids:
                continue
            if keep_resource_ids and _id in keep_resource_ids:
                continue
            if _resource.get("resource_type") in _COMPLETION_SWEEP_RESOURCE_TYPES:
                continue
            if _is_ssm_secret(_resource):
                added_ids.append(_id)
                secret_candidates.append(_resource)
                continue
            if state_pointer_key(_resource) is None:
                workflow.logger.debug(
                    f"record-only row {_id} "
                    f"(resource_type={_resource.get('resource_type')}) - "
                    "unrecorded LAST, after every teardown order settles"
                )
                added_ids.append(_id)
                record_only_candidates.append(_resource)
                continue
            if _resource.get("removal_confirmed_at"):
                # The resources table is a durable PROGRESS LEDGER: this
                # row's engine destroy already succeeded (the CLI persisted
                # the confirmation) — a retry must never repeat a confirmed
                # removal.
                workflow.logger.debug(
                    f"skipping removal-confirmed row {_id} "
                    f"(confirmed at {_resource['removal_confirmed_at']})"
                )
                continue
            added_ids.append(_id)
            if _resource.get("query_only") or _resource.get("parent"):
                parallel_candidates.append(_resource)
            else:
                sequential_candidates.append(_resource)

    # A repeated run_definition destroy legitimately finds no rows after the first
    # sweep. Keep that retry idempotent, but make a broken run_definition link visible.
    if matched_row_count == 0:
        warning = (
            "WARNING: zero resources matched the Run Workflow's schedule ids "
            f"{workflow.to_list(workflow.ref_schedule_ids)!r}; nothing to destroy. "
            "If this Run Workflow should still have resources, the resource-to-run-definition "
            "link is broken."
        )
        workflow.logger.warning(warning)
        workflow.output_to_ui({"warning": warning})

    sequential_candidates = sorted(
        sequential_candidates,
        key=_created_at_sort_key,
        reverse=True,
    )

    # The record-only rows are independent row deletes; sort by _id so the
    # trailing unrecord step is deterministic without requiring a created_at on
    # a non-infrastructure row. A schedule->aws_account connection pointer sorts
    # LAST (a strictly later slot in the sibling chain than every other
    # record-only unrecord): every order of the schedule resolves credentials
    # through it, so it must be the last record-only row removed.
    record_only_candidates = sorted(
        record_only_candidates,
        key=lambda r: (_is_connection_pointer(r), r["_id"]),
    )

    workflow.logger.debug(
        f"parallel teardown candidate ids "
        f"{[r.get('_id') for r in parallel_candidates]}"
    )
    workflow.logger.debug(
        f"sequential teardown candidate ids (reverse created_at order) "
        f"{[r.get('_id') for r in sequential_candidates]}"
    )
    secret_candidates = sorted(secret_candidates, key=lambda r: r["_id"])
    workflow.logger.debug(
        f"SSM secret candidate ids (removed after teardown) "
        f"{[r.get('_id') for r in secret_candidates]}"
    )
    workflow.logger.debug(
        f"record-only candidate ids (unrecorded last) "
        f"{[r.get('_id') for r in record_only_candidates]}"
    )

    parallel_requests = [_teardown_projection(r) for r in parallel_candidates]
    sequential_requests = [_teardown_projection(r) for r in sequential_candidates]
    secret_requests = [_teardown_projection(r) for r in secret_candidates]
    record_only_requests = [_teardown_projection(r) for r in record_only_candidates]
    return parallel_requests, sequential_requests, secret_requests, record_only_requests


def _remove_secrets_and_unrecord_rows_last(workflow, secret_requests, record_only_requests):
    """Emit the trailing STEP - the SSM secret removes, then the record-only
    unrecords, LAST.

    The SSM secret rows are inputs a teardown may still read (a terraform
    row's destroy reads its SSM parameter through ``ssm_name``), so their
    removes run after the barrier below, as ``remove_resource`` orders with
    the default ``must_succeed=True``: a failed SSM delete fails the destroy
    and holds every unrecord after it. They run before the record-only
    unrecords, while the schedule's connection pointer still resolves their
    target credentials.

    The record-only rows are the destroy's argument base and retry evidence
    (defect 45), so their delete must run ONLY after every resource teardown
    order has settled, and NOT at all if one fails. An inline
    ``unrecord_resource`` runs during ``run.py`` evaluation - before any
    teardown order executes - so the delete is emitted as ORDERS instead:

    - ``wait_all(must_complete=True)`` emits one ``check-wait::api`` barrier
      whose ``prior_all`` scope is this workflow's exec order, covering every
      teardown order in both tiers. A resource teardown carries the default
      ``must_succeed=True``; when one settles failed the job fate holds every
      order after the barrier, so no unrecord runs and the rows survive for
      the retry. ``must_complete=True`` also drains: all teardowns attempt
      before the job fails, maximizing removal per pass.
    - each row delete is a ``resource/remove/record`` order carrying the row's
      ``schedule_id`` plus ``{_id, destroy: False}``. The worker routes
      ``resource/remove`` to the CLI resource-remove handler, whose
      ``destroy=False`` branch deletes the
      matched record-only row (no engine teardown). ``remove_resource`` cannot
      emit this: its ``_id`` branch hardcodes ``destroy=True``, and a
      ``destroy=True`` on a pointer-less row has no state to tear down.

    Each unrecord order sets ``must_succeed=False``: the SaaS ``run_complete``
    by-run-definition sweep is the PRIMARY backstop and is gated on a COMPLETED
    destroy. The CLI record-only delete fails loud on an already-gone row, so
    a must-succeed unrecord could fail an otherwise-complete destroy and block
    that primary sweep. The leave-in-place-on-failure guarantee is carried by
    ``must_succeed=True`` on the RESOURCE teardown orders, not these.
    """
    if not secret_requests and not record_only_requests:
        return

    workflow.wait_all(must_complete=True)

    for resource in secret_requests:
        workflow.logger.debug(f"removing SSM secret row {resource}")
        workflow.remove_resource(**resource)

    for request in record_only_requests:
        workflow.logger.debug(f"unrecording record-only row {request}")
        order = workflow.add_resource(
            role="resource/remove/record",
            pargs="resource remove",
            order_type="resource_delete::proxy",
            schedule_id=request["schedule_id"],
            default_values={"_id": request["_id"], "destroy": False},
            human_description="Unrecord record-only row after teardown",
        )
        order["must_succeed"] = False


def run(workflowargs):
    """Main function to process workflow arguments and manage resources."""
    workflow = newWorkflow(workflowargs)
    workflow.archive.run_timeout = 5100

    # required workflow args
    workflow.parse.add_required(key="keep_resources",
                                default="null")

    workflow.parse.add_required(key="ref_schedule_ids")

    workflow.parse.add_optional(key="parallel_overide",
                                default="null")

    # Initialize Variables in workflow
    workflow.init_variables()

    keep_resource_ids = _get_keep_resources(workflow)

    (parallel_requests, sequential_requests,
     secret_requests, record_only_requests) = _get_delete_resources(
        workflow,
        keep_resource_ids=keep_resource_ids)

    # parallel overide set True: remove everything concurrently (an explicit
    # caller opt-in for independent resources — no ordering guarantee).
    # Mirrors the original (_main/run.py:143-151): the combined tier list,
    # all removed inside one parallel window.
    if workflow.get_attr("parallel_overide") and (parallel_requests or sequential_requests):
        workflow.logger.debug("Parallel overide set True")
        workflow.set_parallel()
        for resource in parallel_requests + sequential_requests:
            workflow.logger.debug(f"removing resource {resource}")
            workflow.remove_resource(**resource)
        # wait_all(must_complete=True) inside closes the parallel window and
        # fences the SSM secret removes and the record-only unrecords behind
        # the whole concurrent batch.
        _remove_secrets_and_unrecord_rows_last(workflow, secret_requests, record_only_requests)
        return workflow.get_results()

    # Two tiers, as the original (_main/run.py:153-167): the independent
    # (query_only/parent) tier torn down concurrently under set_parallel(),
    # then unset_parallel() emits the check-wait::api wait row so the
    # sequential tier waits on the whole batch.
    if parallel_requests:
        workflow.set_parallel()
        for resource in parallel_requests:
            workflow.logger.debug(f"removing resource {resource}")
            workflow.remove_resource(**resource)
        workflow.unset_parallel()

    # The sequential reverse-created_at chain. Each remove order depends on
    # the previous one (queue_ids edge), so resources that depend on one
    # another are removed dependency-safe, newest-created first.
    for resource in sequential_requests:
        workflow.logger.debug(f"removing resource {resource}")
        workflow.remove_resource(**resource)

    # The SSM secret rows are removed, then the record-only rows unrecorded,
    # LAST, fenced behind every teardown order by a wait_all(must_complete=True)
    # barrier (user decision).
    _remove_secrets_and_unrecord_rows_last(workflow, secret_requests, record_only_requests)

    return workflow.get_results()
