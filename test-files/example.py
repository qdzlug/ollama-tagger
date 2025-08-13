#!/usr/bin/env python3
"""
A simple example Python script for testing file classification.
This script demonstrates basic Python functionality including functions,
classes, and common programming patterns.
"""

import os
import json
from datetime import datetime

class DataProcessor:
    """A class for processing data with various operations."""
    
    def __init__(self, name: str):
        self.name = name
        self.created_at = datetime.now()
    
    def process_data(self, data: list) -> dict:
        """Process a list of data and return statistics."""
        if not data:
            return {"count": 0, "mean": 0, "sum": 0}
        
        return {
            "count": len(data),
            "mean": sum(data) / len(data),
            "sum": sum(data),
            "min": min(data),
            "max": max(data)
        }
    
    def save_results(self, results: dict, filename: str):
        """Save results to a JSON file."""
        with open(filename, 'w') as f:
            json.dump(results, f, indent=2)

def main():
    """Main function demonstrating the DataProcessor class."""
    processor = DataProcessor("test_processor")
    
    # Sample data
    sample_data = [1, 2, 3, 4, 5, 10, 15, 20]
    
    # Process the data
    results = processor.process_data(sample_data)
    
    print(f"Processor: {processor.name}")
    print(f"Results: {results}")
    
    # Save results
    processor.save_results(results, "output.json")
    print("Results saved to output.json")

if __name__ == "__main__":
    main()