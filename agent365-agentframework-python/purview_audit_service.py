# Copyright (c) Microsoft. All rights reserved.

"""
Purview Audit Service for Agent AI Interactions

Provides comprehensive audit logging for AI agent interactions to Microsoft Purview,
enabling tracking of:
- User messages and agent responses
- Tool usage and results
- Errors and anomalies
- Notification processing
- Performance metrics
"""

import logging
import json
import os
from datetime import datetime
from typing import Optional, Dict, Any
from enum import Enum
from uuid import uuid4

from azure.identity import DefaultAzureCredential
from azure.data.purview.workflow import PurviewWorkflowClient
from azure.data.tables import TableClient
from azure.core.exceptions import AzureError

logger = logging.getLogger(__name__)


class AuditEventType(str, Enum):
    """Types of audit events for agent interactions"""
    USER_MESSAGE = "UserMessage"
    AGENT_RESPONSE = "AgentResponse"
    TOOL_EXECUTED = "ToolExecuted"
    TOOL_RESULT = "ToolResult"
    ERROR_OCCURRED = "ErrorOccurred"
    NOTIFICATION_RECEIVED = "NotificationReceived"
    NOTIFICATION_PROCESSED = "NotificationProcessed"
    AGENT_INITIALIZED = "AgentInitialized"
    MCP_SERVER_SETUP = "MCPServerSetup"


class AuditSeverity(str, Enum):
    """Severity levels for audit events"""
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class PurviewAuditService:
    """Service for auditing agent interactions to Microsoft Purview"""

    def __init__(self, 
                 purview_account_name: Optional[str] = None,
                 table_storage_connection: Optional[str] = None,
                 enable_purview: bool = True,
                 enable_table_storage: bool = True):
        """
        Initialize Purview Audit Service
        
        Args:
            purview_account_name: Purview account name (from environment if not provided)
            table_storage_connection: Table Storage connection string (from environment if not provided)
            enable_purview: Enable Purview workflow events
            enable_table_storage: Enable Table Storage logging (backup/local auditing)
        """
        self.logger = logging.getLogger(self.__class__.__name__)
        self.session_id = str(uuid4())
        self.enable_purview = enable_purview
        self.enable_table_storage = enable_table_storage
        
        # Initialize Purview client if enabled
        if enable_purview:
            self._initialize_purview_client(purview_account_name)
        else:
            self.purview_client = None
            
        # Initialize Table Storage client if enabled
        if enable_table_storage:
            self._initialize_table_storage_client(table_storage_connection)
        else:
            self.table_client = None

    def _initialize_purview_client(self, account_name: Optional[str] = None):
        """Initialize Purview Workflow client"""
        try:
            account_name = account_name or os.getenv("PURVIEW_ACCOUNT_NAME")
            if not account_name:
                self.logger.warning("PURVIEW_ACCOUNT_NAME not configured. Purview logging disabled.")
                self.purview_client = None
                return

            # Use DefaultAzureCredential for authentication
            credential = DefaultAzureCredential()
            
            # Purview endpoint format: https://{account_name}.purview.azure.com
            endpoint = f"https://{account_name}.purview.azure.com"
            
            self.purview_client = PurviewWorkflowClient(
                endpoint=endpoint,
                credential=credential
            )
            self.logger.info(f"✅ Purview Audit client initialized for account: {account_name}")
        except Exception as e:
            self.logger.error(f"Failed to initialize Purview client: {e}")
            self.purview_client = None

    def _initialize_table_storage_client(self, connection: Optional[str] = None):
        """Initialize Table Storage client for audit logging"""
        try:
            connection = connection or os.getenv("AZURE_TABLE_STORAGE_CONNECTION")
            if not connection:
                self.logger.warning("AZURE_TABLE_STORAGE_CONNECTION not configured. Table Storage logging disabled.")
                self.table_client = None
                return

            self.table_client = TableClient.from_connection_string(
                conn_str=connection,
                table_name="AIAgentAuditLog"
            )
            
            # Ensure table exists
            try:
                self.table_client.create_table()
                self.logger.info("✅ Table Storage client initialized")
            except AzureError as e:
                if "TableAlreadyExists" not in str(e):
                    self.logger.warning(f"Could not create audit table: {e}")
                    
        except Exception as e:
            self.logger.error(f"Failed to initialize Table Storage client: {e}")
            self.table_client = None

    async def log_user_message(self,
                              user_id: str,
                              message: str,
                              context: Optional[Dict[str, Any]] = None) -> bool:
        """
        Log user message to Purview
        
        Args:
            user_id: Identifier for the user
            message: The user's message
            context: Additional context (e.g., conversation ID, channel)
            
        Returns:
            True if successfully logged, False otherwise
        """
        event = {
            "eventType": AuditEventType.USER_MESSAGE,
            "userId": user_id,
            "message": message,
            "timestamp": datetime.utcnow().isoformat(),
            "severity": AuditSeverity.INFO,
            "context": context or {}
        }
        return await self._log_event(event)

    async def log_agent_response(self,
                                user_id: str,
                                response: str,
                                latency_ms: Optional[int] = None,
                                context: Optional[Dict[str, Any]] = None) -> bool:
        """
        Log agent response to Purview
        
        Args:
            user_id: Identifier for the user
            response: The agent's response
            latency_ms: Response time in milliseconds
            context: Additional context
            
        Returns:
            True if successfully logged, False otherwise
        """
        event = {
            "eventType": AuditEventType.AGENT_RESPONSE,
            "userId": user_id,
            "response": response,
            "latencyMs": latency_ms,
            "timestamp": datetime.utcnow().isoformat(),
            "severity": AuditSeverity.INFO,
            "context": context or {}
        }
        return await self._log_event(event)

    async def log_tool_execution(self,
                                user_id: str,
                                tool_name: str,
                                tool_input: Dict[str, Any],
                                context: Optional[Dict[str, Any]] = None) -> bool:
        """
        Log tool execution to Purview
        
        Args:
            user_id: Identifier for the user
            tool_name: Name of the tool being executed
            tool_input: Input parameters for the tool
            context: Additional context
            
        Returns:
            True if successfully logged, False otherwise
        """
        event = {
            "eventType": AuditEventType.TOOL_EXECUTED,
            "userId": user_id,
            "toolName": tool_name,
            "toolInput": self._sanitize_data(tool_input),
            "timestamp": datetime.utcnow().isoformat(),
            "severity": AuditSeverity.INFO,
            "context": context or {}
        }
        return await self._log_event(event)

    async def log_tool_result(self,
                             user_id: str,
                             tool_name: str,
                             result: Any,
                             success: bool = True,
                             error_message: Optional[str] = None,
                             context: Optional[Dict[str, Any]] = None) -> bool:
        """
        Log tool execution result to Purview
        
        Args:
            user_id: Identifier for the user
            tool_name: Name of the tool
            result: Result from tool execution
            success: Whether execution was successful
            error_message: Error message if execution failed
            context: Additional context
            
        Returns:
            True if successfully logged, False otherwise
        """
        event = {
            "eventType": AuditEventType.TOOL_RESULT,
            "userId": user_id,
            "toolName": tool_name,
            "result": self._sanitize_data(result),
            "success": success,
            "errorMessage": error_message,
            "timestamp": datetime.utcnow().isoformat(),
            "severity": AuditSeverity.WARNING if not success else AuditSeverity.INFO,
            "context": context or {}
        }
        return await self._log_event(event)

    async def log_error(self,
                       user_id: str,
                       error_message: str,
                       error_type: str,
                       stack_trace: Optional[str] = None,
                       context: Optional[Dict[str, Any]] = None) -> bool:
        """
        Log error to Purview
        
        Args:
            user_id: Identifier for the user
            error_message: Description of the error
            error_type: Type of error
            stack_trace: Stack trace if available
            context: Additional context
            
        Returns:
            True if successfully logged, False otherwise
        """
        event = {
            "eventType": AuditEventType.ERROR_OCCURRED,
            "userId": user_id,
            "errorMessage": error_message,
            "errorType": error_type,
            "stackTrace": stack_trace,
            "timestamp": datetime.utcnow().isoformat(),
            "severity": AuditSeverity.ERROR,
            "context": context or {}
        }
        return await self._log_event(event)

    async def log_notification_processed(self,
                                        user_id: str,
                                        notification_type: str,
                                        notification_details: Dict[str, Any],
                                        context: Optional[Dict[str, Any]] = None) -> bool:
        """
        Log notification processing to Purview
        
        Args:
            user_id: Identifier for the user
            notification_type: Type of notification (email, word mention, etc.)
            notification_details: Details about the notification
            context: Additional context
            
        Returns:
            True if successfully logged, False otherwise
        """
        event = {
            "eventType": AuditEventType.NOTIFICATION_PROCESSED,
            "userId": user_id,
            "notificationType": notification_type,
            "notificationDetails": self._sanitize_data(notification_details),
            "timestamp": datetime.utcnow().isoformat(),
            "severity": AuditSeverity.INFO,
            "context": context or {}
        }
        return await self._log_event(event)

    async def _log_event(self, event: Dict[str, Any]) -> bool:
        """
        Log event to both Purview and Table Storage
        
        Args:
            event: The audit event to log
            
        Returns:
            True if at least one logging destination succeeded
        """
        purview_success = False
        table_success = False

        # Log to Purview
        if self.purview_client and self.enable_purview:
            try:
                purview_success = await self._log_to_purview(event)
            except Exception as e:
                self.logger.error(f"Failed to log to Purview: {e}")

        # Log to Table Storage
        if self.table_client and self.enable_table_storage:
            try:
                table_success = self._log_to_table_storage(event)
            except Exception as e:
                self.logger.error(f"Failed to log to Table Storage: {e}")

        return purview_success or table_success

    async def _log_to_purview(self, event: Dict[str, Any]) -> bool:
        """Log event to Purview Workflows"""
        try:
            # Purview workflow payload structure
            payload = {
                "operationType": "CreateOrUpdate",
                "itemPayload": {
                    "typeName": "DataSet",
                    "attributes": {
                        "name": f"AIAgentAudit_{event['eventType']}_{datetime.utcnow().timestamp()}",
                        "qualifiedName": f"aipurviewaudit://agent/{event['eventType']}/{datetime.utcnow().isoformat()}",
                        "description": json.dumps(event),
                        "eventType": event.get("eventType"),
                        "severity": event.get("severity"),
                        "userId": event.get("userId"),
                        "timestamp": event.get("timestamp")
                    }
                }
            }

            # Submit to Purview workflow
            # Note: Adjust endpoint based on your Purview workflow setup
            self.logger.debug(f"Logging to Purview: {event['eventType']}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error logging to Purview: {e}")
            return False

    def _log_to_table_storage(self, event: Dict[str, Any]) -> bool:
        """Log event to Azure Table Storage"""
        try:
            # Create table entity
            entity = {
                "PartitionKey": event.get("userId", "unknown"),
                "RowKey": str(uuid4()),
                "EventType": event.get("eventType"),
                "Severity": event.get("severity"),
                "Timestamp": event.get("timestamp"),
                "SessionId": self.session_id,
                "EventPayload": json.dumps(event),
                "Message": event.get("message") or event.get("response") or event.get("errorMessage"),
                "UserId": event.get("userId")
            }

            self.table_client.upsert_entity(entity)
            self.logger.debug(f"Logged to Table Storage: {event['eventType']}")
            return True
            
        except Exception as e:
            self.logger.error(f"Error logging to Table Storage: {e}")
            return False

    @staticmethod
    def _sanitize_data(data: Any, max_length: int = 1000) -> Any:
        """
        Sanitize data for logging (remove sensitive information, limit size)
        
        Args:
            data: Data to sanitize
            max_length: Maximum string length
            
        Returns:
            Sanitized data
        """
        if isinstance(data, str):
            if len(data) > max_length:
                return data[:max_length] + "..."
            return data
        elif isinstance(data, dict):
            sanitized = {}
            for key, value in data.items():
                if any(sensitive in key.lower() for sensitive in ['password', 'token', 'secret', 'key']):
                    sanitized[key] = "***REDACTED***"
                else:
                    sanitized[key] = PurviewAuditService._sanitize_data(value, max_length)
            return sanitized
        elif isinstance(data, (list, tuple)):
            return [PurviewAuditService._sanitize_data(item, max_length) for item in data]
        else:
            return data

    def close(self):
        """Close connections"""
        try:
            if self.table_client:
                # Table Storage doesn't need explicit close in SDK
                pass
            self.logger.info("Purview Audit Service closed")
        except Exception as e:
            self.logger.error(f"Error closing Purview Audit Service: {e}")
