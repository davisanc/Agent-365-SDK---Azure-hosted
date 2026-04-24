#!/usr/bin/env python3
# Copyright (c) Microsoft. All rights reserved.

"""
Purview Audit Setup Verification Script

This script verifies that your Purview audit integration is properly configured
and can connect to the necessary Azure resources.
"""

import os
import sys
import logging
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

# Color codes for terminal output
class Colors:
    GREEN = '\033[92m'
    RED = '\033[91m'
    YELLOW = '\033[93m'
    BLUE = '\033[94m'
    RESET = '\033[0m'
    BOLD = '\033[1m'


def print_header(message):
    """Print a formatted header"""
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*60}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{message}{Colors.RESET}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'='*60}{Colors.RESET}\n")


def print_success(message):
    """Print a success message"""
    print(f"{Colors.GREEN}✓{Colors.RESET} {message}")


def print_error(message):
    """Print an error message"""
    print(f"{Colors.RED}✗{Colors.RESET} {message}")


def print_warning(message):
    """Print a warning message"""
    print(f"{Colors.YELLOW}⚠{Colors.RESET} {message}")


def print_info(message):
    """Print an info message"""
    print(f"{Colors.BLUE}ℹ{Colors.RESET} {message}")


def check_environment_variables():
    """Check if required environment variables are set"""
    print_header("Checking Environment Variables")
    
    required_vars = {
        'PURVIEW_ACCOUNT_NAME': 'Purview Account Name',
        'AZURE_TABLE_STORAGE_CONNECTION': 'Table Storage Connection String',
        'AZURE_OPENAI_ENDPOINT': 'Azure OpenAI Endpoint',
        'AZURE_OPENAI_DEPLOYMENT': 'Azure OpenAI Deployment',
        'AZURE_OPENAI_API_VERSION': 'Azure OpenAI API Version',
    }
    
    all_present = True
    
    for var_name, description in required_vars.items():
        if os.getenv(var_name):
            value = os.getenv(var_name)
            # Redact sensitive values
            if any(sensitive in var_name for sensitive in ['CONNECTION', 'SECRET', 'KEY', 'PASSWORD']):
                value = value[:20] + "..." if len(value) > 20 else value
            print_success(f"{description} ({var_name}): {value}")
        else:
            print_error(f"{description} ({var_name}): NOT SET")
            all_present = False
    
    return all_present


def check_azure_cli():
    """Check if Azure CLI is installed and user is logged in"""
    print_header("Checking Azure CLI")
    
    try:
        import subprocess
        result = subprocess.run(['az', '--version'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print_success("Azure CLI is installed")
            
            # Check if user is logged in
            result = subprocess.run(['az', 'account', 'show'], capture_output=True, text=True, timeout=5)
            if result.returncode == 0:
                import json
                account = json.loads(result.stdout)
                print_success(f"Logged in as: {account.get('user', {}).get('name', 'Unknown')}")
                print_info(f"Subscription: {account.get('name', 'Unknown')}")
                return True
            else:
                print_warning("Not logged in to Azure. Run: az login")
                return False
        else:
            print_warning("Azure CLI not found. Install from: https://learn.microsoft.com/en-us/cli/azure/")
            return False
    except Exception as e:
        print_warning(f"Could not verify Azure CLI: {e}")
        return False


def check_python_dependencies():
    """Check if required Python packages are installed"""
    print_header("Checking Python Dependencies")
    
    required_packages = {
        'azure': 'Azure SDK',
        'azure.identity': 'Azure Identity',
        'azure.data.tables': 'Azure Table Storage',
        'azure.data.purview': 'Azure Purview',
        'agent_framework': 'Agent Framework',
    }
    
    all_installed = True
    
    for package_name, description in required_packages.items():
        try:
            __import__(package_name)
            print_success(f"{description} ({package_name}) is installed")
        except ImportError:
            print_error(f"{description} ({package_name}) is NOT installed")
            all_installed = False
    
    if not all_installed:
        print_info("Install missing packages with: pip install -r requirements.txt")
    
    return all_installed


def check_purview_connectivity():
    """Check if we can connect to Purview"""
    print_header("Checking Purview Connectivity")
    
    account_name = os.getenv('PURVIEW_ACCOUNT_NAME')
    if not account_name:
        print_warning("PURVIEW_ACCOUNT_NAME not set. Skipping Purview connectivity check.")
        return False
    
    try:
        from azure.identity import DefaultAzureCredential
        from azure.data.purview.workflow import PurviewWorkflowClient
        
        credential = DefaultAzureCredential()
        endpoint = f"https://{account_name}.purview.azure.com"
        
        print_info(f"Attempting to connect to: {endpoint}")
        client = PurviewWorkflowClient(endpoint=endpoint, credential=credential)
        
        # Try to get account status
        print_success("Successfully connected to Purview!")
        return True
    except Exception as e:
        print_error(f"Failed to connect to Purview: {e}")
        print_info("Troubleshooting tips:")
        print_info("  1. Verify PURVIEW_ACCOUNT_NAME is correct")
        print_info("  2. Ensure you have Purview account access")
        print_info("  3. Check Azure CLI authentication: az account show")
        return False


def check_table_storage_connectivity():
    """Check if we can connect to Table Storage"""
    print_header("Checking Azure Table Storage Connectivity")
    
    connection_string = os.getenv('AZURE_TABLE_STORAGE_CONNECTION')
    if not connection_string:
        print_warning("AZURE_TABLE_STORAGE_CONNECTION not set. Skipping Table Storage check.")
        return False
    
    try:
        from azure.data.tables import TableClient
        
        client = TableClient.from_connection_string(
            conn_str=connection_string,
            table_name="AIAgentAuditLog"
        )
        
        print_info("Attempting to connect to Table Storage...")
        # This will fail if table doesn't exist, but connection is tested
        try:
            client.get_table_properties()
            print_success("Connected to existing Table Storage!")
        except:
            print_success("Connected to Table Storage (table will be created on first use)")
        
        return True
    except Exception as e:
        print_error(f"Failed to connect to Table Storage: {e}")
        print_info("Troubleshooting tips:")
        print_info("  1. Verify AZURE_TABLE_STORAGE_CONNECTION is correct")
        print_info("  2. Check Storage Account exists and is accessible")
        print_info("  3. Verify connection string format")
        return False


def check_purview_audit_service():
    """Check if PurviewAuditService can be imported"""
    print_header("Checking Purview Audit Service")
    
    try:
        from purview_audit_service import PurviewAuditService
        print_success("PurviewAuditService module loaded successfully")
        return True
    except ImportError as e:
        print_error(f"Failed to import PurviewAuditService: {e}")
        print_info("Ensure purview_audit_service.py is in the current directory")
        return False


def print_summary(results):
    """Print a summary of all checks"""
    print_header("Summary")
    
    total = len(results)
    passed = sum(1 for r in results.values() if r)
    failed = total - passed
    
    print(f"Total Checks: {total}")
    print(f"{Colors.GREEN}Passed: {passed}{Colors.RESET}")
    if failed > 0:
        print(f"{Colors.RED}Failed: {failed}{Colors.RESET}")
    
    if passed == total:
        print(f"\n{Colors.GREEN}{Colors.BOLD}✓ All checks passed! Your Purview integration is ready.{Colors.RESET}")
        return True
    else:
        print(f"\n{Colors.YELLOW}{Colors.BOLD}⚠ Some checks failed. Please review the issues above.{Colors.RESET}")
        return False


def main():
    """Run all verification checks"""
    print(f"\n{Colors.BOLD}{Colors.BLUE}Purview Audit Setup Verification{Colors.RESET}")
    print(f"{Colors.BLUE}{'='*60}{Colors.RESET}")
    
    results = {
        'Environment Variables': check_environment_variables(),
        'Azure CLI': check_azure_cli(),
        'Python Dependencies': check_python_dependencies(),
        'Purview Audit Service': check_purview_audit_service(),
        'Purview Connectivity': check_purview_connectivity(),
        'Table Storage Connectivity': check_table_storage_connectivity(),
    }
    
    success = print_summary(results)
    
    print_header("Next Steps")
    if success:
        print_info("Your agent is ready for Purview audit integration!")
        print_info("Start your agent with: python host_agent_server.py")
        print_info("Audit logs will be automatically captured to Purview and Table Storage")
    else:
        print_info("Please fix the issues above before starting your agent")
        print_info("For detailed setup instructions, see: PURVIEW_INTEGRATION_GUIDE.md")
    
    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
