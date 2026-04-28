"""
A2A Protocol server using the official a2a-sdk.
"""
import logging

import httpx
import uvicorn
from a2a.server.apps import A2AStarletteApplication
from a2a.server.request_handlers import DefaultRequestHandler
from a2a.server.agent_execution import AgentExecutor, RequestContext
from a2a.server.events import EventQueue
from a2a.server.tasks import (
    BasePushNotificationSender,
    InMemoryPushNotificationConfigStore,
    InMemoryTaskStore,
    TaskUpdater,
)
from a2a.types import (
    AgentCapabilities,
    AgentCard,
    AgentSkill,
    Part,
    TaskState,
    TextPart,
)
from a2a.utils import new_agent_text_message, new_task

from .workflow import stream_travel_planner, stream_travel_planner_hitl, get_hitl_graph

logging.basicConfig(level=logging.INFO)
_log = logging.getLogger("travel_planner.server")


class TravelPlannerExecutor(AgentExecutor):
    """
    Travel Planner Agent Executor.
    
    Implements the AgentExecutor interface from a2a-sdk to execute
    travel planning workflows.
    """
    
    async def execute(
        self,
        context: RequestContext,
        event_queue: EventQueue,
    ) -> None:
        """
        Execute a travel planning task.
        
        Supports both regular and Human-in-the-Loop (HITL) modes.
        
        HITL mode is triggered by prefixing the message with "[HITL]".
        Subsequent messages in the same context automatically resume the
        paused HITL graph.
        """
        _log.info("task_execution_started message_id=%s", context.message.message_id if context.message else None)
        
        # Get user input
        query = context.get_user_input()
        
        # Get or create task
        task = context.current_task
        if not task:
            task = new_task(context.message)  # type: ignore
            await event_queue.enqueue_event(task)
        
        # Task updater for sending updates
        updater = TaskUpdater(event_queue, task.id, task.context_id)
        context_id = task.context_id

        # ------------------------------------------------------------------
        # Determine execution mode: HITL resume, HITL start, or regular
        # ------------------------------------------------------------------
        is_hitl_resume = False
        if context_id:
            try:
                hitl_graph = get_hitl_graph()
                hitl_state = hitl_graph.get_state(
                    {"configurable": {"thread_id": context_id}}
                )
                # If the graph has pending next-nodes it is paused at an interrupt
                is_hitl_resume = bool(hitl_state.next)
            except Exception:
                is_hitl_resume = False

        hitl_prefix = "[HITL]"
        is_new_hitl = (not is_hitl_resume) and query.lstrip().startswith(hitl_prefix)

        if is_hitl_resume:
            stream_gen = stream_travel_planner_hitl(
                user_request=query,
                context_id=context_id,
                resume_value=query,
            )
        elif is_new_hitl:
            # Strip the [HITL] prefix before passing to the workflow
            actual_request = query.lstrip()[len(hitl_prefix):].lstrip()
            stream_gen = stream_travel_planner_hitl(
                user_request=actual_request,
                context_id=context_id,
            )
        else:
            stream_gen = stream_travel_planner(
                user_request=query,
                context_id=context_id,
            )

        try:
            # Stream the LangGraph workflow execution
            async for item in stream_gen:
                is_task_complete = item['is_task_complete']
                require_user_input = item['require_user_input']
                
                if not is_task_complete and not require_user_input:
                    # Send progress update
                    await updater.update_status(
                        TaskState.working,
                        new_agent_text_message(
                            item['content'],
                            task.context_id,
                            task.id,
                        ),
                    )
                elif require_user_input:
                    # Request user input (HITL interrupt)
                    await updater.update_status(
                        TaskState.input_required,
                        new_agent_text_message(
                            item['content'],
                            task.context_id,
                            task.id,
                        ),
                        final=True,
                    )
                    break
                else:
                    # Task complete - add artifact
                    await updater.add_artifact(
                        [Part(root=TextPart(text=item['content']))],
                        name='travel_itinerary',
                    )
                    await updater.complete()
                    break
            
            _log.info("task_execution_completed task_id=%s", task.id)
            
        except Exception as e:
            _log.error("task_execution_failed task_id=%s error=%s", task.id, e)
            raise
    
    async def cancel(
        self,
        context: RequestContext,
        event_queue: EventQueue
    ) -> None:
        """Cancel a task (not supported)."""
        _log.info("task_cancellation_requested")
        # Not implemented for now
        pass


def create_server(host: str = "0.0.0.0", port: int = 8002):
    """
    Create A2A HTTP server.
    
    Args:
        host: Host to bind to
        port: Port to listen on
    
    Returns:
        Configured Starlette application
    """
    # Define agent capabilities
    capabilities = AgentCapabilities(
        streaming=True,
        push_notifications=False
    )
    
    # Define the plan_trip skill
    skill = AgentSkill(
        id='plan_trip',
        name='Travel Planning',
        description='Plan a complete trip including flights, hotels, restaurants, and transfers',
        tags=['travel', 'planning', 'booking'],
        examples=[
            'Plan a trip to London from New York',
            'Book a weekend getaway to Paris',
            '[HITL] Plan a trip to London from New York for March 15-22, 2 travelers',
        ],
    )
    
    # Create agent card
    agent_card = AgentCard(
        name='Travel Planner Agent',
        description='An AI agent that plans complete trips including flights, hotels, restaurants, and transfers',
        url=f'http://{host}:{port}/',
        version='1.0.0',
        default_input_modes=['text/plain'],
        default_output_modes=['text/plain'],
        capabilities=capabilities,
        skills=[skill],
    )
    
    # Create request handler
    httpx_client = httpx.AsyncClient()
    push_config_store = InMemoryPushNotificationConfigStore()
    push_sender = BasePushNotificationSender(
        httpx_client=httpx_client,
        config_store=push_config_store
    )
    
    request_handler = DefaultRequestHandler(
        agent_executor=TravelPlannerExecutor(),
        task_store=InMemoryTaskStore(),
        push_config_store=push_config_store,
        push_sender=push_sender
    )
    
    # Create A2A Starlette application
    server = A2AStarletteApplication(
        agent_card=agent_card,
        http_handler=request_handler
    )
    
    return server.build()


def start_server(host: str = "0.0.0.0", port: int = 8002):
    """
    Start the A2A HTTP server.
    
    Args:
        host: Host to bind to
        port: Port to listen on
    """
    _log.info("server_starting host=%s port=%s", host, port)

    print(f"Travel Planner Agent starting on {host}:{port}")
    print(f"Agent Card: http://{host}:{port}/.well-known/agent-card.json")
    
    app = create_server(host, port)
    uvicorn.run(app, host=host, port=port)
