from app.core.config import settings
from app.models.schemas import ConversationRead, MessageRead


class SemanticKernelService:
    async def generate_response(
        self,
        conversation: ConversationRead,
        history: list[MessageRead],
        latest_message: str,
    ) -> str:
        if not (
            settings.azure_openai_endpoint
            and settings.azure_openai_api_key
            and settings.azure_openai_chat_deployment
        ):
            return self._demo_response(conversation.channel.value, latest_message)

        try:
            from semantic_kernel import Kernel
            from semantic_kernel.functions import KernelArguments
            from semantic_kernel.connectors.ai.open_ai import AzureChatCompletion
        except ImportError:
            return self._demo_response(conversation.channel.value, latest_message)

        history_text = "\n".join(
            f"{message.direction.value}: {message.content}" for message in history[-8:]
        )

        prompt = (
            "You are an enterprise customer communication assistant. "
            "Respond clearly, safely, and briefly. Preserve continuity across channels. "
            "If the user seems frustrated or requests a person, recommend escalation.\n\n"
            "Channel: {{$channel}}\n"
            "Language: {{$language}}\n"
            "Conversation History:\n{{$history}}\n\n"
            "Customer Message:\n{{$input}}\n\n"
            "Assistant Response:"
        )

        kernel = Kernel()
        kernel.add_service(
            AzureChatCompletion(
                service_id="chat",
                endpoint=settings.azure_openai_endpoint,
                api_key=settings.azure_openai_api_key,
                deployment_name=settings.azure_openai_chat_deployment,
                api_version=settings.azure_openai_api_version,
            )
        )
        response_fn = kernel.create_function_from_prompt(
            function_name="respond",
            plugin_name="communication",
            prompt=prompt,
        )
        result = await kernel.invoke(
            response_fn,
            KernelArguments(
                channel=conversation.channel.value,
                language=conversation.language,
                history=history_text,
                input=latest_message,
            ),
        )
        return str(result).strip()

    @staticmethod
    def _demo_response(channel: str, latest_message: str) -> str:
        return (
            f"[demo:{channel}] I received your message: '{latest_message}'. "
            "A production deployment would use Azure OpenAI through Semantic Kernel "
            "to continue the conversation and preserve context across channels."
        )
