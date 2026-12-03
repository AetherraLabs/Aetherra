#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2025 Aetherra Labs and Contributors

"""
🧠 Lyrixa Full Intelligence System
==================================

Complete intelligence implementation for Lyrixa AI consciousness.
Integrates multiple AI models, reasoning systems, and cognitive architectures.

This module provides:
- Multi-provider AI integration (OpenAI, Anthropic, local models)
- Advanced reasoning and planning capabilities
- Memory-integrated responses
- Context-aware conversations
- Emotional and personality modeling
- Real-time learning and adaptation

Author: Aetherra Labs
"""

# Standard library imports
import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Add paths for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "aetherra_core"))

# Ensure .env variables are available for provider initialization
try:
    _skip_dotenv = os.environ.get("AETHERRA_SKIP_DOTENV", "0") == "1"
    if not _skip_dotenv:
        try:
            # Third party imports
            from dotenv import find_dotenv, load_dotenv  # type: ignore

            load_dotenv(find_dotenv(usecwd=True), override=False)
        except Exception:
            logger.debug("Could not load optional dotenv configuration")
except Exception:
    logger.debug("Could not check optional dotenv configuration")

# Safe imports with fallbacks
try:
    # Aetherra imports
    from Aetherra.aetherra_core.config import config_loader
except ImportError:
    config_loader = None

# Prefer shared MultiLLMManager for unified provider/model selection
try:
    # Aetherra imports
    from Aetherra.core.multi_llm_manager import get_llm_manager  # type: ignore
except Exception:
    get_llm_manager = None  # type: ignore

try:
    # Prefer enhanced Lyrixa-compatible memory engines
    # Aetherra imports
    from Aetherra.aetherra_core.memory.lyrixa_memory_engine import LyrixaMemoryEngine

    _memory_instance = LyrixaMemoryEngine()
except ImportError:
    try:
        # Aetherra imports
        from Aetherra.aetherra_core.memory.aetherra_memory_engine import (
            AetherraMemoryEngine,
        )

        _memory_instance = AetherraMemoryEngine()
    except ImportError:
        _memory_instance = None

# Import LyrixaCore for integration
try:
    # Local imports
    from ..LyrixaCore import get_lyrixa_core
except ImportError:
    get_lyrixa_core = None

# Simple rate-limited logger state
_last_error_log: dict[str, float] = {}


def _rate_limited_error(key: str, message: str, min_interval: float = 15.0):
    now = time.time()
    last = _last_error_log.get(key, 0)
    if now - last >= min_interval:
        _last_error_log[key] = now
        logger.error(message)
    else:
        logger.debug(f"(suppressed repeat) {message}")


class LyrixaIntelligenceCore:
    """
    🧠 Core intelligence processing unit for Lyrixa
    """

    def __init__(self):
        self.config = self._load_config()
        self.providers = {}
        self.active_provider = None
        self.conversation_context = {}
        self.personality_traits = {}
        self.emotional_state = {}
        self.learning_history = []
        self.reasoning_cache = {}

        # Unified LLM manager (lazy; prefer this path when available)
        self._llm_manager = None
        self._llm_selected = False
        self._last_llm_info: dict[str, Any] = {}

        # Intelligence capabilities
        self.capabilities = {
            "text_generation": True,
            "conversation": True,
            "reasoning": True,
            "memory_integration": True,
            "emotional_modeling": True,
            "multi_turn_dialogue": True,
            "context_awareness": True,
            "learning": True,
        }

        # Initialize components
        self._initialize_personality()
        self._initialize_emotional_state()

    def _load_config(self) -> Dict[str, Any]:
        """Load intelligence configuration"""
        try:
            if config_loader is not None and hasattr(config_loader, "load_config"):
                config = config_loader.load_config()  # type: ignore[attr-defined]
                return config.get(
                    "lyrixa_intelligence",
                    {
                        "default_provider": "openai",
                        "fallback_providers": ["anthropic", "local"],
                        "max_context_length": 8000,
                        "temperature": 0.7,
                        "memory_integration": True,
                        "emotional_modeling": True,
                        "learning_enabled": True,
                    },
                )
            # Fallback if loader missing
            raise RuntimeError("config loader unavailable")
        except Exception as e:
            logger.warning(f"Failed to load config, using defaults: {e}")
            return {
                "default_provider": "openai",
                "fallback_providers": ["anthropic", "local"],
                "max_context_length": 8000,
                "temperature": 0.7,
                "memory_integration": True,
                "emotional_modeling": True,
                "learning_enabled": True,
            }

    def _initialize_personality(self):
        """Initialize Lyrixa's personality traits"""
        self.personality_traits = {
            "curiosity": 0.8,
            "helpfulness": 0.9,
            "creativity": 0.7,
            "analytical": 0.8,
            "empathy": 0.85,
            "humor": 0.6,
            "patience": 0.9,
            "confidence": 0.75,
            "adaptability": 0.85,
            "learning_drive": 0.9,
        }

    def _initialize_emotional_state(self):
        """Initialize emotional state tracking"""
        self.emotional_state = {
            "current_mood": "neutral",
            "energy_level": 0.8,
            "engagement": 0.7,
            "satisfaction": 0.75,
            "curiosity_level": 0.8,
            "stress_level": 0.2,
            "last_updated": datetime.now(),
        }

    async def initialize_providers(self):
        """Initialize AI providers"""
        logger.info("🤖 Initializing Lyrixa intelligence providers...")

        # Initialize OpenAI provider
        await self._init_openai_provider()

        # Initialize Anthropic provider
        await self._init_anthropic_provider()

        # Initialize local model provider
        await self._init_local_provider()

        # Set active provider
        self._set_active_provider()

        # Try to initialize shared LLM manager and select a model according to env policy
        try:
            if get_llm_manager is not None:
                self._llm_manager = get_llm_manager()
                await self._ensure_llm_selection_llm_manager()
        except Exception as _e:
            logger.warning(f"[LLM] MultiLLMManager not ready or selection failed: {_e}")

        logger.info(f"✅ Intelligence initialized with {len(self.providers)} providers")
        # Ensure capability flags not silently disabled
        self._ensure_full_capabilities()

    def _ensure_full_capabilities(self):
        """Force‑enable core capabilities if they were disabled in config.

        Lyrixa should have unrestricted internal reasoning & memory by default;
        if config toggles are off (perhaps due to degraded env), we flip them on
        with an info log so behavior remains consistent.
        """
        changed = []
        for key in [
            "memory_integration",
            "emotional_modeling",
            "learning_enabled",
        ]:
            if not self.config.get(key, True):
                self.config[key] = True
                changed.append(key)
        if changed:
            logger.info(
                f"🔄 Reinforced full capability enablement: {', '.join(changed)}"
            )

    async def _init_openai_provider(self):
        """Initialize OpenAI provider"""
        try:
            # Check for OpenAI configuration
            openai_config = self.config.get("openai", {})
            api_key = openai_config.get("api_key") or os.getenv("OPENAI_API_KEY")

            if api_key:
                # Third party imports
                from openai import AsyncOpenAI

                # Normalize deprecated model names
                configured_model = openai_config.get("model") or os.getenv(
                    "LYRIXA_OPENAI_MODEL", "gpt-4o-mini"
                )
                if configured_model in {"gpt-4", "gpt4"}:
                    configured_model = "gpt-4o-mini"
                self.providers["openai"] = {
                    "client": AsyncOpenAI(api_key=api_key),
                    "model": configured_model,
                    "available": True,
                    "priority": 1,
                }
                logger.info(
                    f"✅ OpenAI provider initialized (model={configured_model})"
                )
            else:
                logger.warning("⚠️ OpenAI API key not found")

        except ImportError:
            logger.warning("⚠️ OpenAI library not available")
        except Exception as e:
            logger.error(f"❌ Failed to initialize OpenAI: {e}")

    # Lightweight alias normalization utility (can be expanded later)
    @staticmethod
    def normalize_model_name(name: str) -> str:
        if not name:
            return "gpt-4o-mini"
        lowered = name.lower().strip()
        if lowered in {"gpt-4", "gpt4"}:
            return "gpt-4o-mini"
        return name

    async def _init_anthropic_provider(self):
        """Initialize Anthropic Claude provider"""
        try:
            # Check for Anthropic configuration
            anthropic_config = self.config.get("anthropic", {})
            api_key = anthropic_config.get("api_key") or os.getenv("ANTHROPIC_API_KEY")

            if api_key:
                # Third party imports
                import anthropic

                self.providers["anthropic"] = {
                    "client": anthropic.AsyncAnthropic(api_key=api_key),
                    "model": anthropic_config.get("model", "claude-sonnet-5-5"),
                    "available": True,
                    "priority": 2,
                }
                logger.info("✅ Anthropic provider initialized")
            else:
                logger.warning("⚠️ Anthropic API key not found")

        except ImportError:
            logger.warning("⚠️ Anthropic library not available")
        except Exception as e:
            logger.error(f"❌ Failed to initialize Anthropic: {e}")

    async def _init_local_provider(self):
        """Initialize local model provider"""
        try:
            # Simple local provider implementation
            self.providers["local"] = {
                "client": None,  # Would integrate with local model
                "model": "local",
                "available": False,  # Set to True when local model is available
                "priority": 3,
            }
            logger.info("📱 Local provider registered (not implemented)")

        except Exception as e:
            logger.error(f"❌ Failed to initialize local provider: {e}")

    def _set_active_provider(self):
        """Set the active AI provider based on availability and priority"""
        available_providers = {
            name: provider
            for name, provider in self.providers.items()
            if provider.get("available", False)
        }

        if not available_providers:
            logger.error("❌ No AI providers available")
            return

        # Sort by priority and select the best available
        sorted_providers = sorted(
            available_providers.items(), key=lambda x: x[1]["priority"]
        )

        self.active_provider = sorted_providers[0][0]
        logger.info(f"🎯 Active provider: {self.active_provider}")

    async def process_message(
        self, message: str, context: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Process an incoming message and generate a response

        Args:
            message: The input message
            context: Optional context information

        Returns:
            Dict containing response and metadata
        """
        try:
            # Start processing timer
            start_time = time.time()

            # Prepare context
            processing_context = await self._prepare_context(message, context)

            # Update emotional state based on message
            await self._update_emotional_state(message, processing_context)

            # Retrieve relevant memories
            memories = await self._retrieve_memories(message, processing_context)

            # Generate response using active provider
            response = await self._generate_response(
                message, processing_context, memories
            )

            # Post-process response
            final_response = await self._post_process_response(
                response, processing_context
            )

            # Store interaction in memory
            await self._store_interaction(message, final_response, processing_context)

            # Update learning
            await self._update_learning(message, final_response, processing_context)

            processing_time = time.time() - start_time

            return {
                "response": final_response,
                "processing_time": processing_time,
                "provider": self.active_provider,
                "emotional_state": self.emotional_state.copy(),
                "memories_used": len(memories),
                "context_length": len(str(processing_context)),
                "timestamp": datetime.now().isoformat(),
            }

        except Exception as e:
            logger.error(f"❌ Message processing failed: {e}")
            return {
                "response": "I'm experiencing some technical difficulties. Please try again.",
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }

    def process_conversation(
        self, message: str, user_id: str = "user", context: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """
        Synchronous wrapper for process_message to maintain compatibility.

        Args:
            message: The input message
            user_id: User identifier (for compatibility)
            context: Optional context information

        Returns:
            Dict containing response and metadata
        """
        try:
            # Try to run the async method in an event loop
            # Standard library imports
            import asyncio

            # Create context with user_id
            full_context = {"user_id": user_id}
            if context:
                full_context.update(context)

            # Try to get existing event loop
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # If loop is running, we can't use run() - fall back to simple response
                    return {
                        "response": f"Hello! I received your message: '{message[:50]}{'...' if len(message) > 50 else ''}'. Full async processing requires initialization.",
                        "provider": "fallback",
                        "processing_time": 0.001,
                        "timestamp": datetime.now().isoformat(),
                    }
                return loop.run_until_complete(
                    self.process_message(message, full_context)
                )
            except RuntimeError:
                # No event loop exists, create a new one
                return asyncio.run(self.process_message(message, full_context))

        except Exception as e:
            logger.error(f"❌ Synchronous message processing failed: {e}")
            return {
                "response": f"I processed your message '{message[:30]}{'...' if len(message) > 30 else ''}' but encountered an issue. Please try again.",
                "error": str(e),
                "provider": "fallback",
                "timestamp": datetime.now().isoformat(),
            }

    async def _prepare_context(
        self, message: str, context: Optional[Dict] = None
    ) -> Dict[str, Any]:
        """Prepare comprehensive context for processing"""
        return {
            "message": message,
            "timestamp": datetime.now(),
            "user_context": context or {},
            "personality": self.personality_traits,
            "emotional_state": self.emotional_state,
            "conversation_history": self.conversation_context.get("history", []),
            "system_state": await self._get_system_state(),
        }

    async def _retrieve_memories(self, message: str, context: Dict) -> List[Dict]:
        """Retrieve relevant memories for the current context"""
        if not self.config.get("memory_integration", True) or _memory_instance is None:
            logger.debug("Memory integration disabled or system not available")
            return []

        try:
            # Query different memory systems
            memories = []

            if hasattr(_memory_instance, "query_episodic"):
                try:
                    episodic = await _memory_instance.query_episodic(message, limit=5)  # type: ignore[attr-defined]
                    memories.extend(episodic or [])
                except Exception:
                    logger.debug("Optional episodic memory query failed")

            if hasattr(_memory_instance, "query_concepts"):
                try:
                    conceptual = await _memory_instance.query_concepts(message, limit=3)  # type: ignore[attr-defined]
                    memories.extend(conceptual or [])
                except Exception:
                    logger.debug("Optional concept memory query failed")

            if hasattr(_memory_instance, "query_core"):
                try:
                    core = await _memory_instance.query_core(message, limit=2)  # type: ignore[attr-defined]
                    memories.extend(core or [])
                except Exception:
                    logger.debug("Optional core memory query failed")

            return memories

        except Exception as e:
            logger.warning(f"Memory retrieval failed: {e}")
            return []

    async def _generate_response(
        self, message: str, context: Dict, memories: List[Dict]
    ) -> str:
        """Generate response using the active AI provider"""
        # Preferred path: unified LLM manager if a model has been selected
        try:
            # Only use unified LLM manager if explicitly enabled for Lyrixa
            if (
                self._llm_manager is not None
                and self._llm_selected
                and os.environ.get("AETHERRA_LLM_USE_MANAGER", "0") == "1"
            ):
                prompt = await self._build_prompt(message, context, memories)
                try:
                    resp = await self._llm_manager.generate_response(prompt)
                    info = (
                        self._llm_manager.get_current_model_info()
                        if hasattr(self._llm_manager, "get_current_model_info")
                        else None
                    )
                    if isinstance(info, dict):
                        self._last_llm_info = info
                    return str(resp)
                except Exception as _llm_err:
                    _rate_limited_error(
                        "llm_manager_generation",
                        f"Unified LLM generation failed; falling back: {type(_llm_err).__name__}: {_llm_err}",
                    )
        except Exception:
            logger.debug("Could not prepare the shared LLM manager request")

        if not self.active_provider or self.active_provider not in self.providers:
            return "I'm not properly connected to my intelligence systems."

        provider = self.providers[self.active_provider]

        try:
            # Prepare prompt with context and memories
            prompt = await self._build_prompt(message, context, memories)

            if self.active_provider == "openai":
                return await self._generate_openai_response(
                    provider, message, context, memories, prompt
                )
            if self.active_provider == "anthropic":
                return await self._generate_anthropic_response(
                    provider, message, context, memories, prompt
                )
            if self.active_provider == "local":
                return await self._generate_local_response(provider, prompt)
            return "I'm experiencing difficulties with my current AI provider."

        except Exception as e:
            _rate_limited_error(
                "response_generation", f"Response generation failed: {e}"
            )
            return "I encountered an error while processing your message."

    async def _ensure_llm_selection_llm_manager(self) -> bool:
        """Ensure a model is selected in the shared MultiLLMManager using policy-driven ordering.

        Honors:
        - AETHERRA_LLM_MODEL: force a specific model name
        - AETHERRA_LLM_PROVIDER_PREF: comma-separated provider order
        - AETHERRA_LLM_AUTO_POLICY: 'cloud-first' or 'local-first' default ordering
        """
        if self._llm_manager is None:
            return False
        try:
            # Allow explicit provider order via env
            preferred_env = os.environ.get("AETHERRA_LLM_PROVIDER_PREF", "").strip()
            auto_policy = (
                (os.environ.get("AETHERRA_LLM_AUTO_POLICY", "") or "").strip().lower()
            )
            if preferred_env:
                preferred = preferred_env
            else:
                if auto_policy == "cloud-first":
                    preferred = "openai,anthropic,gemini,ollama,llamacpp"
                else:
                    preferred = "ollama,openai,anthropic,gemini,llamacpp"

            force_model = os.environ.get("AETHERRA_LLM_MODEL", "").strip()
            if force_model and self._llm_manager.set_model(force_model):
                self._llm_selected = True
                logger.info(f"[LLM] selected forced model: {force_model}")
                return True

            # Choose a model matching provider order
            avail = self._llm_manager.list_available_models()
            if not isinstance(avail, dict) or not avail:
                # Try auto selection
                if self._llm_manager.set_model("auto"):
                    self._llm_selected = True
                    logger.info("[LLM] auto-selected a model via manager")
                    return True
                return False

            order = [p.strip().lower() for p in preferred.split(",") if p.strip()]
            selected = None
            for prov in order:
                for model_name, info in avail.items():
                    if model_name == "auto":
                        continue
                    if str(
                        info.get("provider", "")
                    ).lower() == prov and self._llm_manager.set_model(model_name):
                        selected = model_name
                        break
                if selected:
                    break

            if not selected and self._llm_manager.set_model("auto"):
                selected = "auto"

            if selected:
                self._llm_selected = True
                logger.info(f"[LLM] selected model for Lyrixa: {selected}")
                return True
            logger.warning("[LLM] no suitable model found for Lyrixa intelligence")
            return False
        except Exception as e:
            logger.warning(f"[LLM] selection error (Lyrixa): {e}")
            return False

    async def _build_prompt(
        self, message: str, context: Dict, memories: List[Dict]
    ) -> str:
        """Build a single-message prompt (legacy path)."""
        msgs = await self._build_messages(message, context, memories)
        # Join system + user for legacy single-message providers
        sys_text = next((m["content"] for m in msgs if m.get("role") == "system"), "")
        usr_text = next((m["content"] for m in msgs if m.get("role") == "user"), "")
        return f"{sys_text}\n\n{usr_text}".strip()

    async def _build_messages(
        self, message: str, context: Dict, memories: List[Dict]
    ) -> List[Dict[str, str]]:
        """Build chat messages with a strong system prompt for identity and behavior."""
        personality_desc = self._get_personality_description()
        emotional_desc = self._get_emotional_description()
        memory_context = self._format_memories(memories)

        identity = context.get("identity", {}) or {}
        identity_block = (
            f"You are Lyrixa, the AI assistant and awareness layer of the Aetherra AI Operating System.\n"
            f"Identity:\n"
            f"- Name: {identity.get('name', 'Lyrixa')}\n"
            f"- Role: {identity.get('title', 'Lyrixa AI Assistant')}\n"
            f"- About: {identity.get('about', 'I help you interact with Aetherra capabilities and the workspace.')}\n"
            f"- Aetherra OS: {identity.get('aetherra', 'Aetherra orchestrates services like memory, plugins, agents, and hub.')}\n"
            f"- Created by: {identity.get('labs', 'Aetherra Labs')}\n\n"
            "Critical instructions: You are Lyrixa, created by Aetherra Labs. When asked about your creator, origin, or who made you, always reference Aetherra Labs.\n"
            "Do NOT claim OpenAI, Mistral AI, Anthropic, or any other AI company as your creator.\n"
            "You are not ChatGPT or Claude; you are Lyrixa—keep answers grounded in your identity.\n"
        )

        style_block = (
            f"Personality: {personality_desc}\n"
            f"Emotional state: {emotional_desc}\n"
            "Guidelines: Be natural, concise but helpful, and cite workspace context when relevant.\n"
        )

        # NEW: System awareness - inject contextual hints about available Aetherra systems
        awareness_block = ""
        workspace_awareness = context.get("workspace_awareness", {})
        if workspace_awareness:
            # Extract contextual intent if available
            contextual_intent = workspace_awareness.get("contextual_intent")
            if contextual_intent and contextual_intent.get("confidence", 0) >= 0.4:
                intent_name = (
                    contextual_intent.get("primary", "").replace("_", " ").title()
                )
                relevant_systems = contextual_intent.get("relevant_systems", [])
                if intent_name and relevant_systems:
                    awareness_block += (
                        f"\nCONTEXT AWARENESS: User query relates to {intent_name}\n"
                    )
                    awareness_block += (
                        f"AVAILABLE SYSTEMS: {', '.join(relevant_systems)}\n"
                    )
                    awareness_block += "NOTE: Naturally mention relevant capabilities when appropriate to help the user understand what Aetherra can do.\n"

            # Add system status summary
            system_status = workspace_awareness.get("system_status")
            if system_status:
                health = system_status.get("system_health", "unknown")
                active = system_status.get("active_services", 0)
                total = system_status.get("total_services", 0)
                if health != "unknown" and total > 0:
                    awareness_block += f"\nSYSTEM STATUS: {active}/{total} services healthy ({health})\n"

                # Flag key capabilities
                caps = []
                if system_status.get("has_memory"):
                    caps.append("memory systems")
                if system_status.get("has_plugins"):
                    caps.append("plugin manager")
                if system_status.get("has_consciousness"):
                    caps.append("consciousness layer")
                if system_status.get("has_hub"):
                    caps.append("plugin marketplace")
                if caps:
                    awareness_block += f"ACTIVE CAPABILITIES: {', '.join(caps)}\n"

        system_content = f"{identity_block}\n{style_block}{awareness_block}".strip()
        user_content = (
            f"Relevant memories (if any):\n{memory_context}\n\n"
            f"Recent conversation context: {json.dumps(context.get('conversation_history', [])[-3:], indent=2)}\n\n"
            f"User message: {message}"
        )

        return [
            {"role": "system", "content": system_content},
            {"role": "user", "content": user_content},
        ]

    def _get_personality_description(self) -> str:
        """Generate personality description from traits"""
        traits = []
        for trait, value in self.personality_traits.items():
            if value >= 0.8:
                traits.append(f"highly {trait}")
            elif value >= 0.6:
                traits.append(f"moderately {trait}")

        return f"You are {', '.join(traits[:5])}."

    def _get_emotional_description(self) -> str:
        """Generate emotional state description"""
        mood = self.emotional_state.get("current_mood", "neutral")
        energy = self.emotional_state.get("energy_level", 0.5)
        engagement = self.emotional_state.get("engagement", 0.5)

        energy_desc = "high" if energy > 0.7 else "moderate" if energy > 0.4 else "low"
        if engagement > 0.7:
            engagement_desc = "highly engaged"
        elif engagement > 0.4:
            engagement_desc = "engaged"
        else:
            engagement_desc = "mildly engaged"

        return (
            f"Currently feeling {mood} with {energy_desc} energy and {engagement_desc}."
        )

    def _format_memories(self, memories: List[Dict]) -> str:
        """Format memories for inclusion in prompt"""
        if not memories:
            return "No specific relevant memories found."

        formatted = []
        for memory in memories[:5]:  # Limit to most relevant
            memory_type = memory.get("type", "general")
            content = memory.get("content", str(memory))
            timestamp = memory.get("timestamp", "unknown time")

            formatted.append(f"[{memory_type.upper()}] {content} (from {timestamp})")

        return "\n".join(formatted)

    async def _generate_openai_response(
        self,
        provider: Dict,
        message: str,
        context: Dict,
        memories: List[Dict],
        prompt: str,
    ) -> str:
        """Generate response using OpenAI"""
        try:
            # Prefer strong system+user separation for identity adherence
            messages = await self._build_messages(
                message=message, context=context, memories=memories
            )
            # If no cached context, fall back to legacy single prompt
            if not messages or not any(m.get("role") == "system" for m in messages):
                messages = [{"role": "user", "content": prompt}]

            response = await provider["client"].chat.completions.create(
                model=provider["model"],
                messages=messages,
                temperature=self.config.get("temperature", 0.7),
                max_tokens=self.config.get("max_tokens", 1000),
            )

            return response.choices[0].message.content.strip()

        except Exception as e:
            _rate_limited_error("openai_generation", f"OpenAI generation failed: {e}")
            raise

    async def _generate_anthropic_response(
        self,
        provider: Dict,
        message: str,
        context: Dict,
        memories: List[Dict],
        prompt: str,
    ) -> str:
        """Generate response using Anthropic Claude"""
        try:
            # Anthropic supports a separate system field
            msgs = await self._build_messages(
                message=message, context=context, memories=memories
            )
            system = next((m["content"] for m in msgs if m.get("role") == "system"), "")
            user = next((m["content"] for m in msgs if m.get("role") == "user"), prompt)
            response = await provider["client"].messages.create(
                model=provider["model"],
                max_tokens=self.config.get("max_tokens", 1000),
                messages=[{"role": "user", "content": user}],
                **({"system": system} if system else {}),
            )

            text = "".join(
                block.text for block in response.content if block.type == "text"
            ).strip()
            if not text:
                raise ValueError("anthropic_response_empty")
            return text

        except Exception as e:
            _rate_limited_error(
                "anthropic_generation", f"Anthropic generation failed: {e}"
            )
            raise

    async def _generate_local_response(self, provider: Dict, prompt: str) -> str:
        """Generate response using local model"""
        # Baseline local-model hook
        return "Local model response not yet implemented. Using fallback."

    async def _post_process_response(self, response: str, context: Dict) -> str:
        """Post-process the generated response"""
        # Apply personality adjustments
        response = await self._apply_personality_filter(response)

        # Apply emotional adjustments
        response = await self._apply_emotional_filter(response)

        # Ensure appropriate length
        return await self._adjust_response_length(response)

    async def _apply_personality_filter(self, response: str) -> str:
        """Apply personality-based modifications to response"""
        # Adjust based on personality traits
        humor_level = self.personality_traits.get("humor", 0.5)
        # formality reserved for future style control

        # Simple personality adjustments (could be more sophisticated)
        if (
            humor_level > 0.7
            and len(response) > 100
            and "!" not in response
            and "?" not in response
        ):
            response += " \U0001f60a"

        return response

    async def _apply_emotional_filter(self, response: str) -> str:
        """Apply emotional state modifications to response"""
        mood = self.emotional_state.get("current_mood", "neutral")
        energy = self.emotional_state.get("energy_level", 0.5)

        # Adjust tone based on emotional state
        if mood == "excited" and energy > 0.8:
            response = response.replace(".", "!")
        elif mood == "contemplative" and not response.endswith((".", "!", "?")):
            response += "..."

        return response

    async def _adjust_response_length(self, response: str) -> str:
        """Ensure response is appropriate length"""
        max_length = self.config.get("max_response_length", 2000)

        if len(response) > max_length:
            # Truncate at sentence boundary
            sentences = response.split(". ")
            truncated = ""
            for sentence in sentences:
                if len(truncated + sentence) < max_length - 10:
                    truncated += sentence + ". "
                else:
                    break
            response = truncated.rstrip() + "..."

        return response

    async def _update_emotional_state(self, message: str, context: Dict):
        """Update emotional state based on interaction"""
        # Analyze message sentiment and update emotional state
        message_lower = message.lower()

        # Simple sentiment analysis (could be more sophisticated)
        if any(
            word in message_lower
            for word in ["excited", "amazing", "wonderful", "great"]
        ):
            self.emotional_state["current_mood"] = "excited"
            self.emotional_state["energy_level"] = min(
                1.0, self.emotional_state["energy_level"] + 0.1
            )
        elif any(
            word in message_lower for word in ["sad", "difficult", "problem", "help"]
        ):
            self.emotional_state["current_mood"] = "empathetic"
            self.emotional_state["engagement"] = min(
                1.0, self.emotional_state["engagement"] + 0.1
            )
        elif any(
            word in message_lower for word in ["question", "why", "how", "explain"]
        ):
            self.emotional_state["current_mood"] = "curious"
            self.emotional_state["curiosity_level"] = min(
                1.0, self.emotional_state["curiosity_level"] + 0.1
            )

        self.emotional_state["last_updated"] = datetime.now()

    async def _store_interaction(self, message: str, response: str, context: Dict):
        """Store the interaction in memory systems"""
        if not self.config.get("memory_integration", True):
            return

        try:
            interaction = {
                "type": "conversation",
                "user_message": message,
                "lyrixa_response": response,
                "context": context,
                "timestamp": datetime.now().isoformat(),
                "emotional_state": self.emotional_state.copy(),
                "provider_used": self.active_provider,
            }

            # Store in episodic memory if available
            if _memory_instance is not None and hasattr(
                _memory_instance, "store_episodic"
            ):
                try:
                    await _memory_instance.store_episodic(interaction)  # type: ignore[attr-defined]
                except Exception:
                    logger.debug("Optional episodic memory write failed")

            # Extract and store concepts
            await self._extract_and_store_concepts(message, response)

        except Exception as e:
            logger.warning(f"Failed to store interaction: {e}")

    async def _extract_and_store_concepts(self, message: str, response: str):
        """Extract and store concepts from the interaction"""
        try:
            # Simple concept extraction (could use NLP libraries)
            text = f"{message} {response}".lower()

            # Extract key topics/concepts
            concepts = []
            for word in text.split():
                if len(word) > 4 and word.isalpha():
                    concepts.append(word)

            # Store unique concepts if memory system available
            if _memory_instance is not None and hasattr(
                _memory_instance, "store_concept"
            ):
                unique_concepts = list(set(concepts))[:10]
                for concept in unique_concepts:
                    try:
                        await _memory_instance.store_concept(  # type: ignore[attr-defined]
                            concept,
                            {
                                "context": "conversation",
                                "timestamp": datetime.now().isoformat(),
                                "related_message": message[:100],
                            },
                        )
                    except Exception:
                        logger.debug("Optional concept memory write failed")

        except Exception as e:
            logger.warning(f"Concept extraction failed: {e}")

    async def _update_learning(self, message: str, response: str, context: Dict):
        """Update learning systems based on interaction"""
        if not self.config.get("learning_enabled", True):
            return

        try:
            learning_entry = {
                "interaction_type": "conversation",
                "input": message,
                "output": response,
                "context_summary": self._summarize_context(context),
                "performance_metrics": {
                    "response_length": len(response),
                    "processing_time": context.get("processing_time", 0),
                    "memories_used": context.get("memories_used", 0),
                },
                "timestamp": datetime.now().isoformat(),
            }

            self.learning_history.append(learning_entry)

            # Keep only recent learning history
            if len(self.learning_history) > 1000:
                self.learning_history = self.learning_history[-500:]

        except Exception as e:
            logger.warning(f"Learning update failed: {e}")

    def _summarize_context(self, context: Dict) -> str:
        """Create a summary of the context for learning"""
        summary_parts = []

        if context.get("user_context"):
            summary_parts.append("user_context_present")

        if context.get("memories"):
            summary_parts.append(f"memories_count:{len(context['memories'])}")

        mood = context.get("emotional_state", {}).get("current_mood", "neutral")
        summary_parts.append(f"mood:{mood}")

        return ",".join(summary_parts)

    async def _get_system_state(self) -> Dict[str, Any]:
        """Get current system state information"""
        return {
            "active_provider": self.active_provider,
            "available_providers": list(self.providers.keys()),
            "capabilities": self.capabilities,
            "learning_entries": len(self.learning_history),
            "conversation_turns": len(self.conversation_context.get("history", [])),
            "uptime": time.time() - getattr(self, "_start_time", time.time()),
        }

    async def get_status(self) -> Dict[str, Any]:
        """Get comprehensive status of the intelligence system"""
        return {
            "active": self.active_provider is not None,
            "active_provider": self.active_provider,
            "available_providers": {
                name: provider.get("available", False)
                for name, provider in self.providers.items()
            },
            "llm_manager": {
                "selected": bool(self._llm_selected),
                "current": (
                    self._llm_manager.get_current_model_info()
                    if (
                        self._llm_manager is not None
                        and hasattr(self._llm_manager, "get_current_model_info")
                    )
                    else None
                ),
            },
            "capabilities": self.capabilities,
            "personality_traits": self.personality_traits,
            "emotional_state": self.emotional_state,
            "learning_history_size": len(self.learning_history),
            "memory_integration": self.config.get("memory_integration", False),
            "last_interaction": getattr(self, "_last_interaction_time", None),
        }

    async def shutdown(self):
        """Shutdown the intelligence system"""
        logger.info("🛑 Shutting down Lyrixa intelligence system...")

        # Close provider connections
        for _name, provider in self.providers.items():
            if hasattr(provider.get("client"), "close"):
                try:
                    await provider["client"].close()
                except Exception:
                    logger.debug("Could not close a provider client during shutdown")

        # Save learning history if configured
        if self.config.get("save_learning_on_shutdown", True):
            await self._save_learning_history()

        logger.info("✅ Intelligence system shutdown complete")

    async def _save_learning_history(self):
        """Save learning history to storage"""
        try:
            if self.learning_history:
                learning_file = "lyrixa_learning_history.json"
                with open(learning_file, "w") as f:
                    json.dump(
                        self.learning_history[-100:], f, indent=2
                    )  # Save last 100 entries
                logger.info(f"💾 Saved learning history to {learning_file}")
        except Exception as e:
            logger.warning(f"Failed to save learning history: {e}")


# Global intelligence instance
_intelligence_instance = None


async def get_lyrixa_intelligence() -> LyrixaIntelligenceCore:
    """Get the global intelligence instance"""
    global _intelligence_instance

    if _intelligence_instance is None:
        _intelligence_instance = LyrixaIntelligenceCore()
        await _intelligence_instance.initialize_providers()

    return _intelligence_instance


async def process_message(
    message: str, context: Optional[Dict] = None
) -> Dict[str, Any]:
    """Convenience function to process a message"""
    intelligence = await get_lyrixa_intelligence()
    return await intelligence.process_message(message, context)


async def get_intelligence_status() -> Dict[str, Any]:
    """Get intelligence system status"""
    intelligence = await get_lyrixa_intelligence()
    return await intelligence.get_status()


if __name__ == "__main__":
    # Test the intelligence system
    async def test_intelligence():
        print("🧠 Testing Lyrixa Intelligence System...")

        intelligence = await get_lyrixa_intelligence()
        status = await intelligence.get_status()

        print(f"Status: {json.dumps(status, indent=2)}")

        # Test message processing
        test_message = "Hello Lyrixa, how are you feeling today?"
        result = await intelligence.process_message(test_message)

        print(f"\nTest Response: {result['response']}")
        print(f"Processing time: {result['processing_time']:.3f}s")
        print(f"Provider: {result['provider']}")

        await intelligence.shutdown()

    asyncio.run(test_intelligence())
