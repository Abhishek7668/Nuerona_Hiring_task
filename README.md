# Formbricks CLI

A command-line interface for managing a local Formbricks instance, generating realistic test data, and seeding it via APIs.

## Features

- **Up**: Start Formbricks locally using Docker Compose
- **Down**: Stop and clean up the Formbricks instance
- **Generate**: Generate realistic survey data using OpenAI API
- **Seed**: Populate Formbricks with generated data using Management and Client APIs

## Prerequisites

- Python 3.8+
- Docker and Docker Compose
- OpenAI API key (for data generation)
- Formbricks Management API key and Environment ID (for seeding)

## Installation

1. Clone the repository:
```bash
git clone <repository-url>
cd formbricks-cli
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Set up environment variables:
   - Copy `.env.example` to `.env` (if you can create .env files)
   - Or create a `.env` file in the project root with:
   ```
   OPENAI_API_KEY=your_openai_api_key
   FORMBRICKS_BASE_URL=http://localhost:3000
   FORMBRICKS_MANAGEMENT_API_KEY=your_management_api_key
   FORMBRICKS_ENVIRONMENT_ID=your_environment_id
   ```

5. Configure Docker Compose:
   - Edit `docker/docker-compose.yml` and set the required environment variables:
     - `WEBAPP_URL`: Your Formbricks URL (use `http://localhost:3000` for local)
     - `NEXTAUTH_URL`: Same as WEBAPP_URL
     - `NEXTAUTH_SECRET`: Generate using `openssl rand -hex 32`
     - `ENCRYPTION_KEY`: Generate using `openssl rand -hex 32`
     - `CRON_SECRET`: Generate using `openssl rand -hex 32`

## Usage

### Start Formbricks

```bash
python main.py formbricks up
```

This will start Formbricks using Docker Compose. Once started, access it at `http://localhost:3000`.

**Note**: On first run, you'll need to:
1. Create an account in the Formbricks UI
2. Get your Management API key from Settings → API Keys
3. Get your Environment ID from the URL or API response
4. Add these to your `.env` file

### Stop Formbricks

```bash
python main.py formbricks down
```

This gracefully stops and removes the Formbricks containers.

### Generate Data

```bash
python main.py formbricks generate
```

This will:
- Generate 10 realistic users (1 Owner, 9 Managers)
- Generate 5 realistic surveys with questions
- Generate realistic responses for each survey

The data is saved to `data/generated/` as JSON files:
- `users.json`
- `surveys.json`
- `responses.json`

### Seed Data

```bash
python main.py formbricks seed
```

This will:
- Create users via the Management API
- Create surveys via the Management API
- Submit responses via the Client API

**Note**: Make sure Formbricks is running and you have valid API credentials in your `.env` file.

## Project Structure

```
formbricks-cli/
├── main.py                 # CLI entry point
├── formbricks/
│   ├── __init__.py
│   ├── up.py              # Start Formbricks
│   ├── down.py            # Stop Formbricks
│   ├── generate.py        # Generate test data
│   └── seed.py            # Seed data via APIs
├── docker/
│   └── docker-compose.yml # Docker configuration
├── data/
│   └── generated/         # Generated JSON data files
├── requirements.txt       # Python dependencies
└── README.md             # This file
```

## Requirements

The seeding process requires:
- 5 unique surveys with realistic questions
- At least 1 response per survey
- 10 unique users with Manager or Owner roles

## Troubleshooting

### Formbricks won't start
- Check that Docker is running
- Verify all required environment variables are set in `docker/docker-compose.yml`
- Check Docker logs: `docker compose logs -f` (in the docker directory)

### API errors during seeding
- Verify Formbricks is running and accessible
- Check that API keys and Environment ID are correct in `.env`
- Ensure you've created an account and generated API keys in the Formbricks UI

### Data generation fails
- Verify your OpenAI API key is set correctly
- Check that you have API credits/quota available
- Review the error messages for specific issues

## API Documentation

For detailed API documentation, refer to:
- [Formbricks API Documentation](https://formbricks.com/docs/overview/introduction)

## License

[Add your license here]

