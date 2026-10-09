import os
import json
from typing import Dict, Any, List
import networkx as nx

from cad_eco.models import ImpactItem, ChangeInstruction
from cad_eco.adapters.base import CADAdapter

def build_dependency_graph(
    metadata: Dict[str, Any],
    adapter: CADAdapter,
    cad_dir: str = "data/cad"
) -> nx.DiGraph:
    G = nx.DiGraph()
    
    parts_by_file = {}
    parts_by_id = {}
    for p in metadata.get("parts", []):
        G.add_node(p["id"], **p)
        parts_by_file[p["file"]] = p["id"]
        parts_by_id[p["id"]] = p
        
    # 1. Inspect CAD references (App::Link / Drawings)
    for p in metadata.get("parts", []):
        file_path = os.path.join(cad_dir, p["file"])
        if os.path.exists(file_path):
            try:
                refs = adapter.get_references(file_path)
                for ref_file in refs:
                    if ref_file in parts_by_file:
                        target_id = parts_by_file[ref_file]
                        # Edge target_id -> p["id"] means p["id"] depends on target_id
                        G.add_edge(target_id, p["id"], edge_type="link")
            except Exception as e:
                print(f"Warning: Failed to get references for {file_path}: {e}")

    # 2. Add rule-based edges from metadata.json
    for rule in metadata.get("rules", []):
        when = rule.get("when_changed", {})
        source_part = when.get("part")
        
        target_part = None
        if "flag" in rule:
            target_part = rule["flag"].get("part")
        elif "check" in rule:
            target_part = rule["check"].get("part")
            
        if source_part in G and target_part in G:
            G.add_edge(source_part, target_part, edge_type="rule", rule_data=rule)
            
    return G

def analyze_impact(
    changed_part_id: str,
    instruction: ChangeInstruction,
    metadata: Dict[str, Any],
    adapter: CADAdapter,
    cad_dir: str = "data/cad"
) -> List[ImpactItem]:
    G = build_dependency_graph(metadata, adapter, cad_dir)
    
    if changed_part_id not in G:
        raise ValueError(f"Changed part '{changed_part_id}' not found in dependency graph.")
        
    # Find all downstream reachable nodes from changed_part_id
    # Transitive closure
    downstream_nodes = nx.descendants(G, changed_part_id)
    
    impact_items = []
    
    # Process nodes in topological / breadth-first order
    for node_id in sorted(list(downstream_nodes)):
        node_data = G.nodes[node_id]
        
        # Find shortest path from changed_part_id to node_id
        try:
            path = nx.shortest_path(G, changed_part_id, node_id)
        except nx.NetworkXNoPath:
            path = [changed_part_id, node_id]
            
        # Determine edge type along path
        has_rule = False
        for i in range(len(path) - 1):
            u, v = path[i], path[i+1]
            if G.edges[u, v].get("edge_type") == "rule":
                has_rule = True
                break
                
        edge_type = "rule" if has_rule else "link"
        
        # Classification logic
        node_type = node_data.get("type", "part")
        
        if node_type in ["assembly", "drawing"] and not has_rule:
            classification = "Group A (Auto-rebuild)"
            rebuild_status = "Pending Rebuild"
            notes = f"Reference dependent ({node_type}). Automatically scheduled for recompute."
            numeric_check = None
        else:
            classification = "Group B (Flagged compatibility)"
            rebuild_status = "Flagged"
            
            # Find matching rule
            rule_msg = "Requires engineering review for compatibility."
            numeric_check = None
            
            for rule in metadata.get("rules", []):
                when = rule.get("when_changed", {})
                if when.get("part") == changed_part_id and when.get("parameter") == instruction.parameter:
                    flag_part = rule.get("flag", {}).get("part") or rule.get("check", {}).get("part")
                    if flag_part == node_id:
                        rule_msg = rule.get("flag", {}).get("message") or rule.get("check", {}).get("message")
                        
                        # Compute concrete numeric mismatch
                        param_name = rule.get("flag", {}).get("parameter") or rule.get("check", {}).get("parameter")
                        target_file = os.path.join(cad_dir, node_data["file"])
                        try:
                            current_val = adapter.read_parameter(target_file, param_name)
                            diff = abs(instruction.to_value - current_val)
                            numeric_check = {
                                "target_parameter": param_name,
                                "current_val": current_val,
                                "requested_val": instruction.to_value,
                                "mismatch": diff,
                                "message": f"{param_name}: current {current_val} {instruction.unit} vs new {instruction.to_value} {instruction.unit} ({diff} {instruction.unit} clearance/mismatch)"
                            }
                        except Exception as e:
                            numeric_check = {"error": str(e)}
                            
            notes = f"Rule-based compatibility check: {rule_msg}"
            
        item = ImpactItem(
            id=node_id,
            file=node_data["file"],
            type=node_type,
            discovered_via=edge_type,
            path_from_changed=path,
            classification=classification,
            rebuild_status=rebuild_status,
            notes=notes,
            numeric_check=numeric_check
        )
        impact_items.append(item)
        
    return impact_items
