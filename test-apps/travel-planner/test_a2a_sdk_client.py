"""
Test client using the a2a-sdk to interact with the Travel Planner Agent.
"""
import asyncio
import logging
from typing import Any
from uuid import uuid4

import httpx
from a2a.client import A2ACardResolver, A2AClient
from a2a.types import MessageSendParams, SendMessageRequest, SendStreamingMessageRequest

logging.basicConfig(level=logging.WARNING)
logger = logging.getLogger(__name__)

# Silence noisy third-party loggers so test output is readable
for _noisy in ("httpx", "httpcore", "LiteLLM", "LiteLLM Router", "litellm",
               "mcp.client.streamable_http", "a2a.client.card_resolver"):
    logging.getLogger(_noisy).setLevel(logging.WARNING)


def _require_jsonrpc_result(response: Any) -> Any:
    """Return JSON-RPC result or raise a readable error for JSON-RPC failures."""
    root = getattr(response, "root", None)
    if root is None:
        raise RuntimeError(f"Unexpected response object: {type(response).__name__}")

    result = getattr(root, "result", None)
    if result is not None:
        return result

    error = getattr(root, "error", None)
    if error is not None:
        code = getattr(error, "code", "unknown")
        message = getattr(error, "message", str(error))
        raise RuntimeError(f"JSON-RPC error {code}: {message}")

    raise RuntimeError(f"JSON-RPC response has neither result nor error: {type(root).__name__}")


async def test_agent_discovery():
    """Test agent discovery via agent card."""
    print("\n" + "=" * 60)
    print("TEST 1: Agent Discovery")
    print("=" * 60)
    
    base_url = 'http://localhost:8002'
    
    async with httpx.AsyncClient() as httpx_client:
        resolver = A2ACardResolver(
            httpx_client=httpx_client,
            base_url=base_url
        )
        
        # Fetch agent card
        agent_card = await resolver.get_agent_card()
        
        print(f"\nAgent Name: {agent_card.name}")
        print(f"Description: {agent_card.description}")
        print(f"\nSkills:")
        for skill in agent_card.skills:
            print(f"  - {skill.name}: {skill.description}")
        
        return agent_card


async def test_send_message():
    """Test synchronous message sending."""
    print("\n" + "=" * 60)
    print("TEST 2: Send Message (Synchronous)")
    print("=" * 60)
    
    base_url = 'http://localhost:8002'
    
    async with httpx.AsyncClient(timeout=60.0) as httpx_client:
        # Get agent card
        resolver = A2ACardResolver(
            httpx_client=httpx_client,
            base_url=base_url
        )
        agent_card = await resolver.get_agent_card()
        
        # Create client
        client = A2AClient(
            httpx_client=httpx_client,
            agent_card=agent_card
        )
        
        # Send message
        print("\nSending travel planning request...")
        
        send_message_payload: dict[str, Any] = {
            'message': {
                'role': 'user',
                'parts': [
                    {
                        'kind': 'text',
                        'text': 'Plan a trip to London from New York for March 15-22, 2 travelers, budget $3000'
                    }
                ],
                'message_id': uuid4().hex,
            }
        }
        
        request = SendMessageRequest(
            id=str(uuid4()),
            params=MessageSendParams(**send_message_payload)
        )
        
        response = await client.send_message(request)
        result = _require_jsonrpc_result(response)
        
        print(f"\nTask ID: {result.id}")
        print(f"Status: {result.status.state}")
        
        if result.history:
            for msg in result.history:
                if msg.role == 'agent' and msg.parts:
                    for part in msg.parts:
                        if hasattr(part.root, 'text'):
                            print(f"\nResponse:\n{part.root.text}")
        
        if result.artifacts:
            print(f"\nArtifacts: {len(result.artifacts)}")
            for artifact in result.artifacts:
                print(f"\n📄 {artifact.name.upper()}:")
                print("=" * 60)
                for part in artifact.parts:
                    if hasattr(part.root, 'text'):
                        print(part.root.text)
                print("=" * 60)
        
        return response


async def test_send_message_stream():
    """Test streaming message sending."""
    print("\n" + "=" * 60)
    print("TEST 3: Send Message Stream (SSE)")
    print("=" * 60)
    
    base_url = 'http://localhost:8002'
    
    async with httpx.AsyncClient(timeout=60.0) as httpx_client:
        # Get agent card
        resolver = A2ACardResolver(
            httpx_client=httpx_client,
            base_url=base_url
        )
        agent_card = await resolver.get_agent_card()
        
        # Create client
        client = A2AClient(
            httpx_client=httpx_client,
            agent_card=agent_card
        )
        
        # Send streaming message
        print("\nSending travel planning request (streaming)...")
        
        send_message_payload: dict[str, Any] = {
            'message': {
                'role': 'user',
                'parts': [
                    {
                        'kind': 'text',
                        'text': 'Plan a weekend trip to Paris from London for April 10-12, 1 traveler.'
                    }
                ],
                'message_id': uuid4().hex,
            }
        }
        
        streaming_request = SendStreamingMessageRequest(
            id=str(uuid4()),
            params=MessageSendParams(**send_message_payload)
        )
        
        stream_response = client.send_message_streaming(streaming_request)
        
        task_id = None
        async for chunk in stream_response:
            # Handle different event types in streaming response
            if hasattr(chunk, 'root'):
                event = chunk.root

                if hasattr(event, 'error') and event.error is not None:
                    code = getattr(event.error, 'code', 'unknown')
                    message = getattr(event.error, 'message', str(event.error))
                    raise RuntimeError(f"Streaming JSON-RPC error {code}: {message}")
                
                # Check for full task result
                if hasattr(event, 'result'):
                    result = event.result
                    
                    # Check if result is a Task or TaskStatusUpdateEvent
                    if hasattr(result, 'id'):
                        # Full Task object
                        task = result
                        task_id = task.id
                        print(f"\n[Task Result] ID: {task.id}, Status: {task.status.state}")
                        
                        if task.history:
                            # Show latest agent message
                            for msg in reversed(task.history):
                                if msg.role == 'agent' and msg.parts:
                                    for part in msg.parts:
                                        if hasattr(part.root, 'text'):
                                            text = part.root.text
                                            print(f"  → {text[:80]}{'...' if len(text) > 80 else ''}")
                                            break
                                    break
                        
                        if task.status.state == "completed":
                            print("\n✅ Task completed!")
                            if task.artifacts:
                                print(f"\nArtifacts: {len(task.artifacts)}")
                                for artifact in task.artifacts:
                                    print(f"\n📄 {artifact.name.upper()}:")
                                    print("=" * 60)
                                    for part in artifact.parts:
                                        if hasattr(part.root, 'text'):
                                            print(part.root.text)
                                    print("=" * 60)
                    
                    elif hasattr(result, 'task_id'):
                        # TaskStatusUpdateEvent or TaskArtifactUpdateEvent
                        task_id = result.task_id
                        
                        if hasattr(result, 'status'):
                            # TaskStatusUpdateEvent
                            print(f"\n[Status Update] Task: {result.task_id}, Status: {result.status.state}")
                            if hasattr(result.status, 'message') and result.status.message:
                                # Extract text from message if it's a Message object
                                if hasattr(result.status.message, 'parts'):
                                    for part in result.status.message.parts:
                                        if hasattr(part.root, 'text'):
                                            print(f"  → {part.root.text}")
                                else:
                                    print(f"  → {result.status.message}")
                        elif hasattr(result, 'artifact'):
                            # TaskArtifactUpdateEvent (singular)
                            artifact = result.artifact
                            print(f"\n[Artifact Update] Task: {result.task_id}")
                            print(f"\n📄 {artifact.name.upper()}:")
                            print("=" * 60)
                            for part in artifact.parts:
                                if hasattr(part.root, 'text'):
                                    print(part.root.text)
                            print("=" * 60)
                        elif hasattr(result, 'artifacts'):
                            # Fallback: plural artifacts field
                            print(f"\n[Artifact Update] Task: {result.task_id}")
                            for artifact in result.artifacts:
                                print(f"\n📄 {artifact.name.upper()}:")
                                print("=" * 60)
                                for part in artifact.parts:
                                    if hasattr(part.root, 'text'):
                                        print(part.root.text)
                                print("=" * 60)
                        else:
                            print(f"\n[Update] Task: {result.task_id}, Type: {type(result).__name__}")
                
                else:
                    # Unknown event type
                    print(f"\n[Event] Type: {type(event).__name__}")
        
        print(f"\n✅ Streaming completed for task {task_id}!")


async def test_human_in_the_loop():
    """Test human-in-the-loop interaction with multi-turn approval flow."""
    print("\n" + "=" * 60)
    print("TEST 4: Human-in-the-Loop")
    print("=" * 60)

    base_url = 'http://localhost:8002'

    # Shared context_id ties all HITL messages to the same graph thread
    hitl_context_id = uuid4().hex

    # User selections for each step
    user_selections = {
        "flight": "option 2",
        "hotel": "option 1",
        "restaurant": "skip",
        "transfer": "option 3",
    }

    async def send_streaming(httpx_client, text: str) -> tuple[str, bool]:
        """Send a streaming message; return (content, is_complete).

        Streams events until ``input_required`` or ``completed`` is reached.
        Returns the last agent message content and whether the task completed.
        """
        resolver = A2ACardResolver(httpx_client=httpx_client, base_url=base_url)
        agent_card = await resolver.get_agent_card()
        client = A2AClient(httpx_client=httpx_client, agent_card=agent_card)

        payload: dict[str, Any] = {
            'message': {
                'role': 'user',
                'parts': [{'kind': 'text', 'text': text}],
                'message_id': uuid4().hex,
                'context_id': hitl_context_id,
            }
        }
        request = SendStreamingMessageRequest(
            id=str(uuid4()),
            params=MessageSendParams(**payload),
        )

        last_content = ""
        is_complete = False

        async for chunk in client.send_message_streaming(request):
            if not hasattr(chunk, 'root'):
                continue
            event = chunk.root

            if hasattr(event, 'error') and event.error is not None:
                raise RuntimeError(
                    f"Streaming error {event.error.code}: {event.error.message}"
                )

            if not hasattr(event, 'result'):
                continue

            result = event.result

            # Full Task object
            if hasattr(result, 'id') and hasattr(result, 'status'):
                task = result
                state = task.status.state

                # Collect latest agent message
                if task.history:
                    for msg in reversed(task.history):
                        if msg.role == 'agent' and msg.parts:
                            for part in msg.parts:
                                if hasattr(part.root, 'text'):
                                    last_content = part.root.text
                                    break
                            break

                if state == "input_required":
                    # Also capture the status message if present
                    if hasattr(task.status, 'message') and task.status.message:
                        if hasattr(task.status.message, 'parts'):
                            for part in task.status.message.parts:
                                if hasattr(part.root, 'text'):
                                    last_content = part.root.text
                    return last_content, False

                if state == "completed":
                    if task.artifacts:
                        for artifact in task.artifacts:
                            for part in artifact.parts:
                                if hasattr(part.root, 'text'):
                                    last_content = part.root.text
                    is_complete = True
                    return last_content, True

            # TaskStatusUpdateEvent
            elif hasattr(result, 'task_id') and hasattr(result, 'status'):
                state = result.status.state

                if hasattr(result.status, 'message') and result.status.message:
                    if hasattr(result.status.message, 'parts'):
                        for part in result.status.message.parts:
                            if hasattr(part.root, 'text'):
                                last_content = part.root.text

                if state == "input_required":
                    return last_content, False

                if state == "completed":
                    is_complete = True

            # TaskArtifactUpdateEvent
            elif hasattr(result, 'task_id') and hasattr(result, 'artifact'):
                artifact = result.artifact
                for part in artifact.parts:
                    if hasattr(part.root, 'text'):
                        last_content = part.root.text
                is_complete = True

        return last_content, is_complete

    async with httpx.AsyncClient(timeout=120.0) as httpx_client:
        # ── Step 1: Initial HITL request ────────────────────────────────
        print("\nStep 1: Sending HITL travel planning request...")
        initial_message = (
            "[HITL] Plan a trip to London from New York "
            "for March 15-22 2026, 2 travelers, budget $3000"
        )
        content, done = await send_streaming(httpx_client, initial_message)

        if done:
            print("⚠️  Workflow completed without presenting options.")
            print(f"Result:\n{content}")
            return

        print(f"\n📋 Flight options received:")
        print(content)

        # ── Step 2: Select flight option 2 ─────────────────────────────
        selection = user_selections["flight"]
        print(f"\nStep 2: User selects '{selection}'")
        content, done = await send_streaming(httpx_client, selection)

        if done:
            print("⚠️  Workflow completed after flight selection.")
            print(f"Result:\n{content}")
            return

        print(f"\n📋 Hotel options received:")
        print(content)

        # ── Step 3: Select hotel option 1 ──────────────────────────────
        selection = user_selections["hotel"]
        print(f"\nStep 3: User selects '{selection}'")
        content, done = await send_streaming(httpx_client, selection)

        if done:
            print("⚠️  Workflow completed after hotel selection.")
            print(f"Result:\n{content}")
            return

        print(f"\n📋 Restaurant options received:")
        print(content)

        # ── Step 4: Skip restaurant ─────────────────────────────────────
        selection = user_selections["restaurant"]
        print(f"\nStep 4: User selects '{selection}'")
        content, done = await send_streaming(httpx_client, selection)

        if done:
            print("⚠️  Workflow completed after restaurant step.")
            print(f"Result:\n{content}")
            return

        print(f"\n📋 Transfer options received:")
        print(content)

        # ── Step 5: Select transfer option 3 ───────────────────────────
        selection = user_selections["transfer"]
        print(f"\nStep 5: User selects '{selection}'")
        content, done = await send_streaming(httpx_client, selection)

        print(f"\n{'✅' if done else '⚠️'} Final itinerary:")
        print("=" * 60)
        print(content)
        print("=" * 60)

        if done:
            print("\n✅ HITL flow completed successfully!")


async def main():
    """Run streaming test only."""
    print("\n🚀 A2A Travel Planner Agent - Streaming Test")

    try:
        # Test 1: confirm the agent card is reachable
        await test_agent_discovery()

        # Test 3: streaming (async SSE) — the only functional test
        await test_send_message_stream()

        print("\n" + "=" * 60)
        print("✅ Streaming test completed successfully!")
        print("=" * 60 + "\n")

    except Exception as e:
        print(f"\n❌ Test failed with error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
