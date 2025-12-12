package main

import (
    "log"
)

// wsHub is the global hub instance
var wsHub *Hub

// Hub maintains the set of active clients and broadcasts messages to the
// clients.
type Hub struct {
    // Registered clients.
    clients map[*Client]bool

    // Inbound messages from the clients.
    Broadcast chan interface{}

    // Register requests from the clients.
    Register chan *Client

    // Unregister requests from clients.
    Unregister chan *Client
}

func NewHub() *Hub {
    return &Hub{
        Broadcast:  make(chan interface{}),
        Register:   make(chan *Client),
        Unregister: make(chan *Client),
        clients:    make(map[*Client]bool),
    }
}

func (h *Hub) Run() {
    log.Println("wsHub running")
    for {
        select {
        case client := <-h.Register:
            h.clients[client] = true
            log.Printf("client registered, total=%d", len(h.clients))
        case client := <-h.Unregister:
            if _, ok := h.clients[client]; ok {
                delete(h.clients, client)
                close(client.send)
                log.Printf("client unregistered, total=%d", len(h.clients))
            }
        case message := <-h.Broadcast:
            for client := range h.clients {
                select {
                case client.send <- message:
                default:
                    close(client.send)
                    delete(h.clients, client)
                }
            }
        }
    }
}
