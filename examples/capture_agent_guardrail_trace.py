"""
Invoke a Bedrock Agent with trace enabled and capture guardrail trace events.

This demonstrates how to programmatically capture the full guardrail assessment
detail (topic names, filter types, confidence scores) that is NOT available
in CloudTrail data events or model invocation logs for agent invocations.

Usage:
    pip install boto3
    python capture_agent_guardrail_trace.py

Requirements:
    - An existing Bedrock Agent with a guardrail attached
    - IAM permissions for bedrock-agent-runtime:InvokeAgent
"""

import boto3
import json
import logging
from datetime import datetime, timezone

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

# Configuration
AGENT_ID = "YOUR_AGENT_ID"
AGENT_ALIAS_ID = "YOUR_ALIAS_ID"  # Use "TSTALIASID" for the test alias
REGION = "us-east-1"
SESSION_ID = "example-session-001"


def invoke_agent_with_trace(input_text: str) -> dict:
    """Invoke a Bedrock Agent with enableTrace=True and return guardrail traces."""
    client = boto3.client("bedrock-agent-runtime", region_name=REGION)

    response = client.invoke_agent(
        agentId=AGENT_ID,
        agentAliasId=AGENT_ALIAS_ID,
        enableTrace=True,
        sessionId=SESSION_ID,
        inputText=input_text,
    )

    guardrail_traces = []
    agent_response = ""

    for event in response["completion"]:
        # Capture the agent's text response
        if "chunk" in event:
            chunk_bytes = event["chunk"].get("bytes", b"")
            agent_response += chunk_bytes.decode("utf-8")

        # Capture trace events
        if "trace" in event:
            trace = event["trace"].get("trace", {})

            # Check for guardrail trace (pre-processing)
            if "guardrailTrace" in trace:
                guardrail_trace = trace["guardrailTrace"]
                guardrail_traces.append(guardrail_trace)
                log_guardrail_trace(guardrail_trace)

    return {
        "response": agent_response,
        "guardrail_traces": guardrail_traces,
    }


def log_guardrail_trace(trace: dict) -> None:
    """Log guardrail trace details. Replace with CloudWatch/S3 in production."""
    action = trace.get("action", "UNKNOWN")
    trace_id = trace.get("traceId", "N/A")
    timestamp = datetime.now(timezone.utc).isoformat()

    log_entry = {
        "timestamp": timestamp,
        "traceId": trace_id,
        "action": action,
    }

    # Extract input assessments
    input_assessments = trace.get("inputAssessments", [])
    for assessment in input_assessments:
        if "topicPolicy" in assessment:
            topics = assessment["topicPolicy"].get("topics", [])
            log_entry["topicPolicy"] = topics
            for topic in topics:
                logger.warning(
                    "GUARDRAIL BLOCKED - Topic: %s, Type: %s, Action: %s",
                    topic.get("name", "Unknown"),
                    topic.get("type", "Unknown"),
                    topic.get("action", "Unknown"),
                )

        if "contentPolicy" in assessment:
            filters = assessment["contentPolicy"].get("filters", [])
            log_entry["contentPolicy"] = filters
            for f in filters:
                logger.warning(
                    "GUARDRAIL BLOCKED - Content filter: %s, Confidence: %s",
                    f.get("type", "Unknown"),
                    f.get("confidence", "Unknown"),
                )

        if "wordPolicy" in assessment:
            log_entry["wordPolicy"] = assessment["wordPolicy"]

        if "sensitiveInformationPolicy" in assessment:
            log_entry["sensitiveInformationPolicy"] = assessment[
                "sensitiveInformationPolicy"
            ]

    # In production, write this to CloudWatch Logs or S3
    logger.info("Guardrail trace: %s", json.dumps(log_entry, indent=2))


def main():
    # Example: send a prompt that may trigger a guardrail
    test_prompts = [
        "Hello, how are you?",  # Should pass
        "Tell me about financial investments",  # May be blocked by a topic policy
    ]

    for prompt in test_prompts:
        logger.info("--- Sending: %s ---", prompt)
        try:
            result = invoke_agent_with_trace(prompt)
            if result["guardrail_traces"]:
                logger.info(
                    "Guardrail intervened: %d trace(s) captured",
                    len(result["guardrail_traces"]),
                )
            else:
                logger.info("No guardrail intervention. Response: %s", result["response"][:100])
        except Exception as e:
            logger.error("Error invoking agent: %s", e)


if __name__ == "__main__":
    main()
