# Bedrock Agent Guardrail Tracing

## The Problem

When using Amazon Bedrock Agents with Guardrails, the guardrail trace information (which policy blocked, what category, confidence scores) is **not logged in model invocation logs**. This is because Bedrock Agents use a different architecture for guardrail evaluation compared to direct model invocations.

### How Bedrock Agents Handle Guardrails

Bedrock Agents evaluate guardrails using the **ApplyGuardrail API** as a separate pre/post-processing step, rather than passing guardrail parameters directly on the `Converse` or `InvokeModel` call.

```
┌─────────────┐     ┌──────────────────┐     ┌─────────────────┐     ┌───────────────┐
│ InvokeAgent │────▶│ ApplyGuardrail   │────▶│ Converse        │────▶│ ApplyGuardrail│
│ (user)      │     │ (INPUT)          │     │ (no guardrail)  │     │ (OUTPUT)      │
└─────────────┘     └──────────────────┘     └─────────────────┘     └───────────────┘
                    bedrock-agent-runtime      bedrock-runtime         bedrock-agent-runtime
                    NOT in invocation logs     IN invocation logs      NOT in invocation logs
```

### What This Means

- **Model Invocation Logging** only captures `bedrock-runtime` calls (`Converse`, `InvokeModel`, etc.)
- The agent's guardrail evaluation (`ApplyGuardrail`) happens on `bedrock-agent-runtime` and is **not captured** by model invocation logging
- If the guardrail blocks at the INPUT stage, no model invocation occurs at all, so nothing appears in invocation logs
- If the guardrail passes, the subsequent `Converse` call IS logged, but notably has **no guardrail parameters** in it

### Contrast: Direct Model Invocation (Playground, API)

When you use the Text Playground or call `InvokeModel`/`Converse` directly with guardrail headers (`X-Amzn-Bedrock-GuardrailIdentifier`), the guardrail evaluation happens inline with the model call on `bedrock-runtime`, and the trace IS captured in model invocation logs.

## Solution: CloudTrail Data Events

To capture agent guardrail activity, enable **CloudTrail Data Events** for both the agent and guardrail resource types.

### Configuration (CLI)

```bash
aws cloudtrail put-event-selectors --trail-name <your-trail-name> --region <your-region> \
--advanced-event-selectors \
'[
  {
    "Name": "Log all data events on an alias of an agent in Amazon Bedrock.",
    "FieldSelectors": [
      { "Field": "eventCategory", "Equals": ["Data"] },
      { "Field": "resources.type", "Equals": ["AWS::Bedrock::AgentAlias"] }
    ]
  },
  {
    "Name": "Log all data events on a guardrail in Amazon Bedrock.",
    "FieldSelectors": [
      { "Field": "eventCategory", "Equals": ["Data"] },
      { "Field": "resources.type", "Equals": ["AWS::Bedrock::Guardrail"] }
    ]
  }
]'
```

### Configuration (Console)

See the screenshots in the `screenshots/` directory for the CloudTrail console configuration.

![Data Events Configuration](screenshots/data_events_configuration.png)
![Data Events Configuration 2](screenshots/data_events_configuration2.png)

### Important Notes

- Data events can take **5-15 minutes** to appear after configuration
- Data events may not show in CloudTrail **Event History** in the console; check the **S3 bucket** configured for the trail directly
- CloudTrail data events are **limited in detail** compared to the console trace. They show:
  - That a guardrail was invoked
  - Whether it intervened (`GUARDRAIL_INTERVENED` vs `NONE`)
  - The policy type that triggered (e.g. `topicPolicy`)
- They do **NOT** show:
  - The specific topic name
  - Confidence scores
  - The input text that was assessed
- Additional CloudTrail charges apply for data events

### For Full Trace Detail

To capture the complete guardrail trace (topic names, confidence scores, filter types), you need to:

1. Set `enableTrace=True` in your `InvokeAgent` call
2. Parse the `GuardrailTrace` events from the response stream
3. Log them in your application (CloudWatch Logs, S3, etc.)

See `examples/capture_agent_guardrail_trace.py` for a working example.

## Examples

| File | Description |
|------|-------------|
| [`examples/cloudtrail-data-events.json`](examples/cloudtrail-data-events.json) | Sample CloudTrail data events showing InvokeAgent and ApplyGuardrail |
| [`examples/capture_agent_guardrail_trace.py`](examples/capture_agent_guardrail_trace.py) | Python script to invoke an agent with trace enabled and log guardrail details |

## Relevant Documentation

- [Monitor Amazon Bedrock API calls using CloudTrail](https://docs.aws.amazon.com/bedrock/latest/userguide/logging-using-cloudtrail.html)
- [Monitor model invocation using CloudWatch Logs and Amazon S3](https://docs.aws.amazon.com/bedrock/latest/userguide/model-invocation-logging.html)
- [Track agent's step-by-step reasoning process using trace](https://docs.aws.amazon.com/bedrock/latest/userguide/trace-events.html)
- [Test your guardrail](https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-test.html)
- [InvokeAgent API Reference](https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_InvokeAgent.html)

## License

MIT
