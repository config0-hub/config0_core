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

import json
import os

from config0_publisher.json_helpers import print_json
from config0_publisher.loggerly import Config0Logger

# Workflow runtime depends on config0_publisher, not its peer execgroup runtime.
# Mirror state_pointer.UNSET_SENTINELS here; the CLI regression pins parity.
_UNSET_STATEFUL_IDS = ("", "null", "None", "none", "_random", None)


class _CmEnvVars:
    """
    Collects a tf_executor order's env vars from the workflow's variables, the
    environment and the defaults below
    """

    def __init__(self, workflow):
        self.workflow = workflow
        self.env_vars = {}

        # ref/revisit 543524
        # phases working with tag 0.103
        self.common_keys = [
            "TMP_BUCKET",
            "LOG_BUCKET",
            "APP_DIR",
            "STATEFUL_DIR",
            "STATEFUL_ID",
            "REMOTE_STATEFUL_BUCKET",
            "RUN_SHARE_DIR",
            "SHARE_DIR",
            "CONFIG0_RESOURCE_JSON_FILE",
            "CONFIG0_PHASES_JSON_FILE",
            "PHASES_PARAMS_HASH",
            "SCHEDULE_ID",
            "RUN_ID",
            "JOB_INSTANCE_ID",
            "TIMEOUT",
            "TF_RUNTIME"
        ]

        self.standard_lambda_keys = [
            "BUILD_TIMEOUT"
        ]

    @staticmethod
    def _default():
        return {
            "TIMEOUT": "600"
        }

    @staticmethod
    def _default_lambda():
        return {
            "AWS_DEFAULT_REGION": "us-east-1"
        }

    def add(self, keys, default_values=None):
        if default_values:
            keys.extend(default_values.keys())

        for key in list(set(keys)):
            if key in self.env_vars:
                continue
            if self.workflow.get_attr(key.lower()):
                self.env_vars[key] = self.workflow.get_attr(key.lower())
            elif os.environ.get(key):
                self.env_vars[key] = os.environ[key]
            elif default_values and key in default_values:
                self.env_vars[key] = default_values[key]

    def set_lambda(self):
        self.add(self.standard_lambda_keys,
                 self._default_lambda())

    def set_resource(self):
        # resource_configs is the decoded resource_configs_hash; env_vars is
        # optional in it.
        self.update(self.workflow.resource_configs.get("env_vars"))

    def update(self, env_vars=None):
        if not env_vars:
            return

        for key, value in env_vars.items():
            if key.upper() in self.env_vars:
                continue
            self.env_vars[key.upper()] = value

    def set_common(self):
        self.add(self.common_keys,
                 self._default())

        # Leave the unset ID to the execution runtime's state-pointer resolver.
        if ("STATEFUL_ID" in self.env_vars
                and self.env_vars["STATEFUL_ID"] in _UNSET_STATEFUL_IDS):
            del self.env_vars["STATEFUL_ID"]

    def validate(self, env_vars=None, include_num=None):
        if not env_vars:
            env_vars = self.env_vars

        for _key, _value in env_vars.items():
            if include_num:
                try:
                    number_value = int(_value)
                except (TypeError, ValueError):
                    number_value = None
                if number_value:
                    env_vars[_key] = f"{_value}"
                    continue
            if _value is True:
                env_vars[_key] = "True"
            elif _value is False:
                env_vars[_key] = "False"
            elif _value is None:
                env_vars[_key] = "None"


class _TFRunExec:
    """
    Builds the tf_executor order for the engine, which runs the
    Terraform/OpenTofu code in Lambda or CodeBuild based on the timeout
    (over 800 seconds selects CodeBuild).
    """

    def __init__(self, workflow):
        self.workflow = workflow
        self._set_tf_runtime()

        self.cmvars = _CmEnvVars(workflow=workflow)
        self.cmvars.set_common()
        self.cmvars.set_lambda()

        # transfer the common vars here
        self.env_vars = self.cmvars.env_vars

        # ref 4532643623642
        if self.workflow.get_attr("runtime_env_vars"):
            self.env_vars.update(self.workflow.runtime_env_vars)

        # cloud specific variables storage
        self._add_aws_ssm()

        self.cmvars.validate(self.env_vars,
                             include_num=True)

    # ref 3241245124321
    def _set_tf_runtime(self):
        _tf_binary = None
        _tf_version = None

        if self.workflow.get_attr("tf_runtime"):
            _binary, _version = self.workflow.tf_runtime.split(":")
            _tf_binary = "tofu" if _binary in ["tofu", "opentofu"] else "terraform"
            _tf_version = _version
        if not _tf_binary:
            _tf_binary = "terraform"
            _tf_version = "1.5.4"

        self.workflow.set_variable("tf_runtime",
                                   f"{_tf_binary}:{_tf_version}")

    def _add_aws_ssm(self):
        if not self.workflow.get_attr("ssm_name"):
            return

        self.env_vars["SSM_NAME"] = self.workflow.ssm_name


class _Config0Resource:
    """
    This variables and settings to insert the resource, which
    is typically a cloud infrastructure in the Config0 resource db.
    They include things like query keys, lables, etc that we use
    to interact with Config0 resource db
    """

    def __init__(self, workflow):
        self.workflow = workflow

        # set additional vars
        self.provider = workflow.provider
        self.type = workflow.resource_type
        self.name = workflow.resource_name

        self._parse_resource_configs()
        self._set_env_vars()

        self.tfrun_exec = _TFRunExec(self.workflow)

        self._set_base_values()

    def _parse_resource_configs(self):
        resource_configs = self.workflow.resource_configs

        if resource_configs.get("output_keys"):
            self.output_keys = resource_configs["output_keys"]
        else:
            self.output_keys = []

        self.output_keys.extend(["tf_runtime"])

        if resource_configs.get("output_prefix_key"):
            self.output_prefix_key = resource_configs["output_prefix_key"]
        else:
            self.output_prefix_key = self.name

        if resource_configs.get("values"):
            self.values = resource_configs["values"]
        else:
            self.values = {}

    def _set_env_vars(self):
        cmvars = _CmEnvVars(workflow=self.workflow)
        cmvars.set_common()
        cmvars.set_resource()
        self.env_vars = cmvars.env_vars

        # The order's CodeBuild compute size, beside its TIMEOUT: the CLI keeps
        # it from the order's env_vars and config0_publisher sends it as the
        # engine payload's compute_type. Absent means the engine's default.
        if self.workflow.get_attr("compute_type"):
            self.env_vars["BUILD_COMPUTE_TYPE"] = self.workflow.compute_type

        cmvars.validate(self.env_vars,
                        include_num=False)

    def _set_base_values(self):
        self.values["resource_type"] = self.type
        self.values["name"] = self.name
        self.values["provider"] = self.provider
        self.values["tf_runtime"] = self.workflow.tf_runtime

        if self.workflow.resource_id:
            self.values["resource_id"] = self.workflow.resource_id

    def get_inputargs(self):
        human_description = (
            f'creating resource type: "{self.type}" name: "{self.name}"'
        )

        inputargs = {
            "display": True,
            "env_vars": json.dumps(self.env_vars),
            "name": self.name,
            "human_description": human_description,
            "stateful_id": self.workflow.stateful_id
        }

        if self.workflow.remote_stateful_bucket:
            inputargs["remote_stateful_bucket"] = self.workflow.remote_stateful_bucket

        if self.workflow.get_attr("timeout"):
            inputargs["timeout"] = self.workflow.timeout

        return inputargs

    def get_output_inputargs(self):
        overide_values = {
            "name": self.name,
            "resource_type": self.type,
            "ref_schedule_id": self.workflow.schedule_id,
            "publish_keys_hash": self.workflow.serialize(self.output_keys, json=False)
        }

        if self.workflow.resource_id:
            overide_values["resource_id"] = self.workflow.resource_id

        if self.output_prefix_key:
            overide_values["prefix_key"] = self.output_prefix_key

        return {
            "overide_values": overide_values,
            "automation_phase": "infrastructure",
            "human_description": f'Output resource name "{self.name}" type "{self.type}"',
        }


class _TFConfigHelper:
    """
    The Terraform Execution Helper that helps organize and manage
    things like TF vars that are used to create terraform.tfvars file
    """
    def __init__(self, workflow):
        self.classname = 'TFConfigHelper'
        self.logger = Config0Logger(self.classname)
        self.logger.debug(f"Instantiating {self.classname}")

        self.workflow = workflow
        self.type = self.workflow.terraform_type
        self.workflow.verify_variables()

        self.tf_vars = self.workflow.tf_vars if self.workflow.get_attr("tf_vars") else {}
        self.config0_resource = _Config0Resource(self.workflow)

    def _get_tf_configs(self):
        if self.workflow.get_attr("cloud_tags_hash"):
            self.tf_vars["cloud_tags"] = {
                "value": json.dumps(self.workflow.deserialize(self.workflow.cloud_tags_hash, json=True)),
                "type": "dict",
                "key": "cloud_tags"
            }

        tf_configs = {
            "tf_runtime": self.workflow.tf_runtime,
            "tf_vars": self.tf_vars,
            "resource_configs": {}
        }

        if self.type:
            tf_configs["terraform_type"] = self.type

        keys_to_include = [
            "include_keys",
            "exclude_keys",
            "maps"
        ]

        for key in keys_to_include:
            if not self.workflow.resource_configs.get(key):
                continue
            tf_configs["resource_configs"][key] = self.workflow.resource_configs[key]

        self._add_provider_maps(tf_configs)

        return tf_configs

    def _add_provider_maps(self, tf_configs):
        if self.workflow.get_attr("provider") == "aws":
            tf_configs["resource_configs"].setdefault("maps", {})["region"] = "aws_default_region"

        if self.workflow.get_attr("provider") == "do":
            tf_configs["resource_configs"].setdefault("maps", {})["region"] = "do_region"

    def _add_cloudprovider(self):
        # add cloud provider specific regions
        if self.config0_resource.values.get("aws_default_region"):
            self.config0_resource.values["region"] = self.config0_resource.values["aws_default_region"]
        elif self.config0_resource.values.get("do_region"):
            self.config0_resource.values["region"] = self.config0_resource.values["do_region"]

    def _get_config0_resource_exec_settings(self):
        self._add_cloudprovider()

        _settings = {
            "tf_runtime_settings_hash": self.workflow.serialize({
                "env_vars": self.config0_resource.tfrun_exec.env_vars,
                "tf_configs": self._get_tf_configs()  # terraform variables and other settings
            }, json=False),  # runtime: e.g. Codebuild/Lambda
            "resource_runtime_settings_hash": self.workflow.serialize({
                "env_vars": self.config0_resource.env_vars,
                "provider": self.config0_resource.provider,  # provider e.g. aws, config0, do
                "type": self.config0_resource.type,  # resource_type e.g. server, rds, load balancer
                "values": self.config0_resource.values
            }, json=False)   # when executing config0 resource
        }

        if os.environ.get("DEBUG_WORKFLOW"):
            print_json(_settings)

        return _settings

    def get_execgroup_inputargs(self):
        # add the main env var
        _settings = self._get_config0_resource_exec_settings()
        self.config0_resource.env_vars["CONFIG0_RESOURCE_EXEC_SETTINGS_HASH"] = self.workflow.serialize(_settings, json=False)

        return self.config0_resource.get_inputargs()


def run(workflowargs):
    workflow = newWorkflow(workflowargs)

    workflow.parse.add_required(key="provider",
                                types="str")

    workflow.parse.add_required(key="execgroup_ref",
                                types="str")

    workflow.parse.add_required(key="resource_name",
                                types="str")

    workflow.parse.add_required(key="resource_type",
                                types="str")

    workflow.parse.add_required(key="resource_configs_hash",
                                types="str")

    workflow.parse.add_optional(key="terraform_type",
                                default="null",
                                types="str")

    workflow.parse.add_optional(key="tf_vars_hash",
                                default="null",
                                types="str")

    workflow.parse.add_optional(key="resource_id",
                                default="null",
                                types="str")

    workflow.parse.add_optional(key="runtime_env_vars",
                                types="dict")

    # ref 4532643623642 — the tf_exec_env channel. TFConstructor
    # (config0_publisher terraform.py _get_runtime_env_vars) hands this workflow
    # its serialized runtime env vars under runtime_env_vars_hash, and the
    # per-order state-key identity (TFSTATE_ACCOUNT_ID, TFSTATE_REGION,
    # TFSTATE_RUN_DEFINITION, TFSTATE_WORKFLOW, TFSTATE_EXECGROUP) rides ONLY this
    # channel. It must be DECLARED: get_attr serves declared keys only, so the
    # undeclared read below returned None and the whole hash was silently
    # dropped before TF_RUNTIME_SETTINGS.env_vars was sealed (live: vpc run
    # williaumwu_ymdw2c failed in the state-key build with every field missing).
    workflow.parse.add_optional(key="runtime_env_vars_hash",
                                default="null",
                                types="str")

    workflow.parse.add_optional(key="timeout",
                                default=1650,
                                types="int")

    # CodeBuild compute size for this order's engine run (AWS values:
    # BUILD_GENERAL1_SMALL|MEDIUM|LARGE|XLARGE|2XLARGE). CodeBuild target only;
    # no default, the engine's own project default applies when unset.
    workflow.parse.add_optional(key="compute_type",
                                types="str")

    workflow.parse.add_optional(key="cloud_tags_hash",
                                default='null',
                                types="str")

    workflow.parse.add_optional(key="stateful_id",
                                default="_random",
                                types="str")

    workflow.parse.add_optional(key="remote_stateful_bucket",
                                tags="resource,docker",
                                default="null",
                                types="str,null")

    workflow.parse.add_optional(key="publish_to_saas",
                                default="true",
                                types="bool")

    workflow.parse.add_optional(key="tf_runtime",
                                default="tofu:1.13.11",
                                types="str")

    workflow.parse.add_optional(key="ssm_name",
                                tags="resource,docker",
                                types="str")

    # publish_resource -> output_resource_to_ui
    workflow.add_subworkflow('config0-hub:::config0_core::output_resource_to_ui')

    # Initialize Variables in workflow
    workflow.init_variables()
    workflow.init_execgroups()
    workflow.init_subworkflows()

    # add the execgroup
    workflow.add_execgroup(workflow.execgroup_ref,
                           "cloud_resource")

    workflow.reset_execgroups()

    # terraform variables
    if workflow.get_attr("tf_vars_hash"):
        workflow.set_variable("tf_vars",
                              workflow.deserialize(workflow.tf_vars_hash, json=True))

    # terraform executor runtime environment variables
    # (injected into the engine run, Lambda or CodeBuild)
    if workflow.get_attr("runtime_env_vars_hash"):
        workflow.set_variable("runtime_env_vars",
                              workflow.deserialize(workflow.runtime_env_vars_hash, json=True))

    # configures config0 resource db
    # e.g. values, env_vars, query keys, add_keys, exclude_keys, maps, etc.
    workflow.set_variable("resource_configs",
                          workflow.deserialize(workflow.resource_configs_hash, json=True))

    tfconfig = _TFConfigHelper(workflow)
    inputargs = tfconfig.get_execgroup_inputargs()
    workflow.cloud_resource.insert(**inputargs)

    if workflow.get_attr("publish_to_saas"):
        output_inputargs = tfconfig.config0_resource.get_output_inputargs()
        workflow.output_resource_to_ui.insert(display=True,
                                              **output_inputargs)

    return workflow.get_results()
