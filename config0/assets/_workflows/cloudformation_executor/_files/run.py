"""Run one AWS CloudFormation change set and record the selected outputs."""

import json

from config0_commons.util.labels import to_snake


def run(wf):
    stack_name = wf.required("stack_name", types="str")
    aws_default_region = wf.required("aws_default_region", types="str")
    template_body = wf.required("template_body", types="str")
    parameters_json = wf.optional("parameters", default="{}", types="str")
    capabilities = wf.optional("capabilities", default=[], types="list")
    wf.optional("output_keys", default="null", types="str")
    timeout = wf.optional("timeout", default=1650, types="int")
    wf.add_execgroup("config0-hub:::aws::cloudformation", "cloudformation")

    wf.verify_variables()

    parameters = json.loads(parameters_json)
    if not isinstance(parameters, dict) or not all(isinstance(value, str) for value in parameters.values()):
        raise ValueError("CloudFormation parameters must be JSON mapping AWS names to strings")
    allowed = ("CAPABILITY_IAM", "CAPABILITY_NAMED_IAM", "CAPABILITY_AUTO_EXPAND")
    if not all(name in allowed for name in capabilities):
        raise ValueError(f"CloudFormation capabilities must be a list of: {', '.join(allowed)}")
    outputs = wf.get_attr("output_keys")
    keys = [key.strip() for key in outputs.split(",")] if outputs else []
    if "" in keys or len({to_snake(key) for key in keys}) != len(keys):
        raise ValueError("CloudFormation output keys must be nonempty and distinct after conversion to snake case")
    wf.execgroups.cloudformation.insert(
        resource_type="cloudformation_stack",
        provider="aws",
        name=stack_name,
        timeout=timeout,
        env_vars=json.dumps({
            "CFN_REGION": aws_default_region,
            "CFN_TEMPLATE_BODY": template_body,
            "CFN_PARAMETERS": json.dumps(parameters),
            "CFN_CAPABILITIES": json.dumps(capabilities),
            "CFN_OUTPUT_KEYS": json.dumps(keys),
            "BUILD_TIMEOUT": str(timeout),
        }),
    )
