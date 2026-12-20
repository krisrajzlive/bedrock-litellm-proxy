# AWS deployment plan

Status: **plan only**. Nothing has been created in AWS.

## What the lab account allows

Checked with read-only and dry-run calls:

| Item | Result |
|------|--------|
| Start a `t3.small` or `t3.medium` EC2 instance | Allowed (dry run) |
| Start it with the one existing instance profile (`EMR_EC2_DefaultRole`) | Refused |
| Existing IAM role that Lambda can use | None |
| Create a new IAM role | **Not tested**. This decides whether Lambda can be deployed |
| Default VPC | Present |
| Look up AWS prices through the API | Refused |

## Target design

```mermaid
flowchart LR
    you[aws lambda invoke] --> fn
    subgraph vpc[Default VPC]
        fn[Lambda function] -- "private IP, port 4000" --> proxy["EC2 t3.small<br>LiteLLM proxy in Docker"]
    end
    proxy --> bedrock[Amazon Bedrock]
```

- The proxy has no inbound rule from the internet. Only the Lambda security group can reach port 4000.
- The Lambda has no public URL. You call it with `aws lambda invoke`.
- The EC2 instance has a public IP so that it can download the image and reach Bedrock.
  The Lambda needs no NAT gateway, because it only talks to the proxy.
- One CloudFormation template creates everything, so one command removes it again.

## Why the proxy goes on EC2

| Option | Verdict |
|--------|---------|
| EC2 `t3.small` | **Chosen.** The proxy used about 700 MB of memory when idle locally, so 2 GB is enough |
| Proxy inside its own Lambda | No. The image is 2.7 GB and the proxy took about 45 seconds to start locally, so cold starts would be very slow |
| ECS Fargate | No. It needs more IAM roles than EC2 and adds more parts |
| LiteLLM as a library inside the Lambda | Simplest and cheapest, but then there is no proxy |

## Steps

### 0. Test whether a role can be created (do this first)

Create a role that Lambda can assume, with `AWSLambdaVPCAccessExecutionRole` attached.

If AWS refuses, Lambda cannot be deployed on this account. Stop here, check the
course instructions for a role name you are meant to use, or stay local.

### 1. Give the proxy access to Bedrock

- **Preferred:** an EC2 role allowed to call `bedrock:InvokeModel` and
  `bedrock:InvokeModelWithResponseStream` on the models in `litellm_config.yaml`.
  No keys are stored on the server.
- **Fallback, if the role is refused:** copy the temporary lab keys to the server.
  They expire with the lab session, so the deployed proxy stops working until you update them.

With the preferred option, remove the four `aws_*` key lines from the server's copy of
`litellm_config.yaml` and keep only the region.

### 2. Write the CloudFormation template

- Two security groups: one for the Lambda, one for the proxy that accepts port 4000 from the first.
- EC2 instance with a start-up script that installs Docker, writes the config and runs the proxy.
  Pin the LiteLLM image to a fixed version, not `latest`.
- Lambda function with `lambda/handler.py`, placed in the VPC, timeout 65 seconds,
  `LITELLM_BASE_URL` set to the instance's private IP.
- The proxy key passed in as a hidden (`NoEcho`) parameter.

The start-up script is readable by anyone with EC2 access to the account, so use a
proxy key that you use nowhere else.

### 3. Deploy and test

```powershell
aws cloudformation deploy --template-file template.yaml --stack-name litellm-lambda --capabilities CAPABILITY_IAM
```

`template.yaml` does not exist yet. After deploying, call the function with `aws lambda invoke`.

### 4. Remove it

```powershell
aws cloudformation delete-stack --stack-name litellm-lambda
```

## Cost

Approximate `us-east-1` list prices, not confirmed for this account. Check the AWS pricing page.

| Item | About |
|------|-------|
| `t3.small` | $0.021 per hour |
| Public IPv4 address | $0.005 per hour |
| 20 GB disk | $1.60 per month |
| Lambda at test volume | Close to zero |

Left running all month this is about **$20 of the $25 credit**, before any model calls.
Stop the instance when you are not using it, and delete the stack when you are done.
