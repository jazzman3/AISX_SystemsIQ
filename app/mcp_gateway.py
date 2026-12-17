"""Optional stdio read-only tool; token stays server-side."""
import os,httpx
from mcp.server.fastmcp import FastMCP
mcp=FastMCP('SystemsIQ')
@mcp.tool()
def dashboard()->dict:
    """Retrieve engineering dashboard with authorized viewer credential."""
    r=httpx.get(os.getenv('SYSTEMSIQ_URL','http://127.0.0.1:8000')+'/api/dashboard',headers={'Authorization':'Bearer '+os.environ['SYSTEMSIQ_VIEWER_TOKEN']},timeout=15);r.raise_for_status();return r.json()
if __name__=='__main__':mcp.run()
