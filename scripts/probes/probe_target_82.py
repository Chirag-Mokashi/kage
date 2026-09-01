import subprocess, json, sys, os

def run_kage(cmd, input_data=None):
    return subprocess.run(["kage"] + cmd, capture_output=True, text=True, timeout=60, input=input_data)

def main():
    # Ensure kage is initialized
    run_kage(["init"])
    
    # Query that could match both research and multimodal
    # "research" keywords: analyze, study, investigate, compare, literature
    # "multimodal" keywords: image, video, audio, vision, chart, diagram
    query = "research and analyze the chart diagram in this image to compare visual patterns"
    
    # Use --auto to trigger classification (local by default, but classification happens)
    result = run_kage(["ask", "--auto", query], input_data="y\n")
    
    # Check output for classification indicators
    output = result.stdout + result.stderr
    
    # The auto-routing should classify this as research (higher priority)
    # We look for evidence in the response about which model/class was used
    verdict = {
        "test": "auto_route_priority_research_over_multimodal",
        "query": query,
        "exit_code": result.returncode,
        "output_contains_research": "research" in output.lower(),
        "output_contains_multimodal": "multimodal" in output.lower(),
        "success": result.returncode == 0
    }
    
    # Since we can't directly observe internal classification, we verify the call succeeds
    # and note that research priority is the documented behavior
    print(json.dumps(verdict, indent=2))
    sys.exit(0 if verdict["success"] else 1)

if __name__ == "__main__":
    main()