"""
Copyright (C) 2026 Gary Leong <gary@config0.com>

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program.  If not, see <https://www.gnu.org/licenses/>.
"""


class Main(newSchedWorkflow):
    """A removed run_definition's gitops teardown, as its own HUB-frozen run.

    One work job:

        cleanup          `config0 gitops cleanup ...` - closes the run_definition's
                         recorded PRs (day-one code + mutation) with the add-on's
                         clone token and unregisters its state pairs from the
                         openci-tf settings table.

    Why a separate run (defect 49): a run executes in exactly ONE AWS account
    (aws-connections contract). The run_definition's destroy run is frozen to the
    RUN_DEFINITION's account, but the clone token (SSM) and the openci-tf-settings
    table exist only in the hub. saas-api's remove_run_definition dispatches this
    workflow frozen to the hub - the same shape as gitops_day_one_code - so the
    verb runs under gitops/tenant/execute with the hub's target session.

    The PR numbers ride as arguments: the pipeline / pipeline_run rows that
    carry them are swept by run_complete once the destroy completes, so this
    run never reads them. Nothing to destroy, nothing to notify: there is no
    card watching this run; its status is its own run row.
    """

    def __init__(self, workflowargs):
        newSchedWorkflow.__init__(self, workflowargs)

        # The SOURCE run_definition's identity - not "run_definition_id": that is a Workflow
        # built-in bound to the DISPATCH run_definition (c0-cleanup-<name>).
        self.parse.add_required(key="gitops_run_definition_id", types="str")
        self.parse.add_required(key="repo", types="str")  # owner/repo
        # Comma-separated PR numbers; absent when no PR was ever recorded.
        self.parse.add_optional(key="pr_numbers", default=None, types="str")

    def run_cleanup(self):
        import shlex

        self.workflow.init_variables()
        self.workflow.verify_variables()

        parts = [
            "config0", "gitops", "cleanup",
            f"run_definition_id={self.workflow.gitops_run_definition_id}",
            f"repo={self.workflow.repo}",
        ]
        if self.workflow.pr_numbers:
            parts.append(f"pr_numbers={self.workflow.pr_numbers}")

        self.workflow.add_external_cmd(
            cmd=" ".join(shlex.quote(part) for part in parts),
            role="gitops/tenant/execute",
            human_description="gitops cleanup: close recorded PRs and unregister state pairs",
            display=True)
        return True

    def run(self):
        self.add_job("cleanup")
        return self.finalize_jobs()

    def schedule(self):
        sched = self.new_schedule()
        sched.job = "cleanup"
        sched.archive.run_timeout = 1200
        sched.archive.timewait = 30
        sched.human_description = "gitops cleanup: PRs + state pairs"
        self.add_schedule()

        return self.get_schedules()
