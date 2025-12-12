package main

import (
    "log"
    "time"

    "github.com/gorilla/websocket"
)

// Client is a middleman between the websocket connection and the hub.
type Client struct {
    hub *Hub

    // The websocket connection.
    conn *websocket.Conn

    // Buffered channel of outbound messages.
    send chan interface{}
}

func (c *Client) WritePump() {
    defer func() {
        c.hub.Unregister <- c
        c.conn.Close()
    }()

    for {
        select {
        case message, ok := <-c.send:
            if !ok {
                // The hub closed the channel.
                c.conn.WriteMessage(websocket.CloseMessage, []byte{})
                return
            }

            if err := c.conn.WriteJSON(message); err != nil {
                log.Printf("websocket write error: %v", err)
                return
            }
        case <-time.After(60 * time.Second):
            // send ping to keep connection alive
            if err := c.conn.WriteMessage(websocket.PingMessage, nil); err != nil {
                log.Printf("websocket ping error: %v", err)
                return
            }
        }
    }
}
