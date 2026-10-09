import os
import networkx as nx
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def render_dependency_graph(
    G: nx.DiGraph,
    changed_part_id: str,
    out_png_path: str
) -> str:
    os.makedirs(os.path.dirname(out_png_path), exist_ok=True)
    
    fig, ax = plt.subplots(figsize=(8, 5), dpi=150)
    
    pos = nx.spring_layout(G, seed=42, k=1.5)
    
    node_colors = []
    for node in G.nodes():
        if node == changed_part_id:
            node_colors.append('#e74c3c')  # Red/orange for changed part
        elif G.nodes[node].get("type") in ["assembly", "drawing"]:
            node_colors.append('#3498db')  # Blue for Group A
        else:
            node_colors.append('#f39c12')  # Amber for Group B
            
    edge_colors = []
    edge_styles = []
    for u, v in G.edges():
        if G.edges[u, v].get("edge_type") == "rule":
            edge_colors.append('#e67e22')
            edge_styles.append('dashed')
        else:
            edge_colors.append('#7f8c8d')
            edge_styles.append('solid')
            
    nx.draw_networkx_nodes(G, pos, node_color=node_colors, node_size=1200, alpha=0.9, ax=ax)
    nx.draw_networkx_labels(G, pos, font_size=8, font_color='white', font_weight='bold', ax=ax)
    
    for (u, v), color, style in zip(G.edges(), edge_colors, edge_styles):
        nx.draw_networkx_edges(
            G, pos, edgelist=[(u, v)],
            edge_color=color, style=style,
            arrows=True, arrowsize=15, width=1.5, ax=ax
        )
        
    plt.title(f"Dependency Graph (Target: {changed_part_id})", fontsize=11, fontweight='bold')
    plt.axis('off')
    plt.tight_layout()
    plt.savefig(out_png_path)
    plt.close(fig)
    
    return out_png_path
