#!/usr/bin/env python3
"""
Sample Python code for testing file classification
This file contains various Python constructs for comprehensive testing
"""

import os
import sys
import json
import logging
from typing import List, Dict, Optional
from dataclasses import dataclass
from datetime import datetime


@dataclass
class User:
    """User data model"""
    id: int
    name: str
    email: str
    created_at: datetime
    is_active: bool = True


class UserManager:
    """Manages user operations"""
    
    def __init__(self):
        self.users: Dict[int, User] = {}
        self.logger = logging.getLogger(__name__)
    
    def create_user(self, name: str, email: str) -> User:
        """Create a new user"""
        user_id = len(self.users) + 1
        user = User(
            id=user_id,
            name=name,
            email=email,
            created_at=datetime.now()
        )
        self.users[user_id] = user
        self.logger.info(f"Created user: {name}")
        return user
    
    def get_user(self, user_id: int) -> Optional[User]:
        """Get user by ID"""
        return self.users.get(user_id)
    
    def list_active_users(self) -> List[User]:
        """Get all active users"""
        return [user for user in self.users.values() if user.is_active]
    
    def deactivate_user(self, user_id: int) -> bool:
        """Deactivate a user"""
        user = self.users.get(user_id)
        if user:
            user.is_active = False
            self.logger.info(f"Deactivated user: {user.name}")
            return True
        return False


def setup_logging():
    """Configure logging"""
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )


def load_config(config_path: str) -> Dict:
    """Load configuration from JSON file"""
    try:
        with open(config_path, 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        return {"default": "config"}
    except json.JSONDecodeError as e:
        logging.error(f"Invalid JSON in config: {e}")
        return {}


def main():
    """Main application entry point"""
    setup_logging()
    
    # Create user manager
    manager = UserManager()
    
    # Create some test users
    users = [
        ("Alice Johnson", "alice@example.com"),
        ("Bob Smith", "bob@example.com"),
        ("Carol Davis", "carol@example.com")
    ]
    
    for name, email in users:
        user = manager.create_user(name, email)
        print(f"Created: {user.name} ({user.id})")
    
    # List active users
    active_users = manager.list_active_users()
    print(f"\nActive users: {len(active_users)}")
    
    # Deactivate a user
    if manager.deactivate_user(2):
        print("User 2 deactivated")
    
    # Show remaining active users
    active_users = manager.list_active_users()
    print(f"Remaining active users: {len(active_users)}")


if __name__ == "__main__":
    main()