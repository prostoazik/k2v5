# Taxi Service Project (K2v2)

This project implements a taxi calling service with microservices architecture.

## Components

- **Backend Services**:
  - API Gateway (Node.js)
  - User Service (Python/FastAPI)
  - Order Service (Python/FastAPI)
  - Geo Service (Go)

- **Frontend Applications**:
  - Client App (React): For passengers to order taxis
  - Driver App (React): For drivers to accept orders and navigate
  - Admin Panel (React): For admins and dispatchers to manage users and orders

## Running the Project

1. Start the backend services:
   ```bash
   cd infra
   docker-compose up -d
   ```

2. Start the client applications:
   - Client App: `cd clients/client-app && npm start` (runs on port 3000)
   - Driver App: `cd clients/driver-app && npm start` (runs on port 3001)
   - Admin Panel: `cd clients/admin-panel && npm start` (runs on port 3002)

Note: Adjust ports if needed to avoid conflicts.

## Features

- Passengers can register, login, and order taxis with start/end locations.
- Drivers can login, view available orders, accept them, and navigate.
- Admins can view users and orders.
- Orders are processed via Kafka and stored in databases.