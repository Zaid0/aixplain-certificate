# Policy Navigator API

A FastAPI-based intelligent agent for navigating government policies, regulations, and legal documents using AI.

## Features

- **GDPR Document Search**: Vector-based search through GDPR articles and recitals
- **Federal Register Integration**: Real-time policy status checks and executive order tracking
- **Case Law Search**: Query relevant court rulings via CourtListener API
- **Conversation History**: Track and analyze user interactions
- **Slack Integration**: Automatic conversation summaries via webhook

## Prerequisites

- Python 3.8+
- aiXplain API key
- (Optional) CourtListener API token
- (Optional) Slack webhook URL

## Installation

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd policy-navigator
   ```

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Set up environment variables**
   
   Create a `.env` file in the project root:
   ```env
   AIXPLAIN_API_KEY=your_aixplain_api_key
   # or
   TEAM_API_KEY=your_team_api_key
   
   # Optional
   COURTLISTENER_API_TOKEN=your_courtlistener_token
   SLACK_WEBHOOK_URL=your_slack_webhook_url
   ```

## Project Structure

```
policy-navigator/
├── main.py                    # FastAPI application entry point
├── agents.py                  # PolicyNavigatorAgent main class
├── controllers/
│   └── gdpr_controller.py     # GDPR vectorstore management
├── tools/
│   ├── courtlistener_tool.py  # CourtListener API integration
│   └── federal_register_tool.py # Federal Register API integration
├── helpers/
│   └── slack_notifier.py      # Slack webhook notifications
├── routes/
│   └── agent.py               # API route handlers
├── static/
│   └── index.html             # Web interface
└── requirements.txt
```

## Running the Application

**Start the server:**
```bash
python main.py
```

The application will be available at:
- Web Interface: http://localhost:8000
- API Documentation: http://localhost:8000/docs
- Health Check: http://localhost:8000/health

## API Endpoints

### Core Endpoints

- `GET /` - Serve web interface
- `GET /health` - Health check
- `GET /agent/status` - Agent status and component tests

### Agent Endpoints

- `POST /api/agent/query` - Send query to agent
  ```json
  {
    "query": "Is Executive Order 14067 still in effect?",
    "context": {}
  }
  ```

- `GET /api/agent/conversation-history` - Get conversation history
- `POST /api/agent/clear-history` - Clear conversation history
- `GET /api/agent/gdpr-stats` - Get GDPR index statistics

## Available Tools

The agent has access to the following tools:

1. **Search GDPR Documents** - Vector similarity search through GDPR articles and recitals
2. **Check Policy Status** - Query Federal Register for policy and executive order status
3. **Search Case Law** - Find relevant court rulings and legal precedents

## Example Queries

```python
# Check executive order status
"Is Executive Order 14067 still in effect?"

# Search GDPR compliance requirements
"What are the GDPR requirements for data processing consent?"

# Find case law
"Has Section 230 of the Communications Decency Act been challenged in court?"
```

## Configuration

### GDPR Index

The application uses a pre-configured GDPR index ID: `68d90cd8536b9dd4a9d68d8f`

To create a new index:
```python
agent = PolicyNavigatorAgent(initialize_data=True, gdpr_file_path="path/to/gdpr.txt")
```

### Slack Notifications

Conversation summaries are automatically sent to Slack when:
- Conversation history is cleared
- Session ends
- Conversation reaches 20 messages

## Development

**Run with auto-reload:**
```bash
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Test components:**
```python
from agents import PolicyNavigatorAgent

agent = PolicyNavigatorAgent(initialize_data=False)
test_results = agent.test_components()
print(test_results)
```

## Troubleshooting

**Agent not initialized:**
- Verify your `AIXPLAIN_API_KEY` or `TEAM_API_KEY` is set correctly
- Check that the aiXplain SDK is installed: `pip install aixplain`

**GDPR search not working:**
- Ensure the GDPR index exists with ID `68d90cd8536b9dd4a9d68d8f`
- Verify network connectivity to aiXplain services

**Federal Register API errors:**
- The API has rate limits; wait a few moments between requests
- Check https://www.federalregister.gov/developers for API status
