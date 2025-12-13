import React, { useState, useEffect } from 'react';
import axios from 'axios';
import './App.css';

function App() {
  const [admin, setAdmin] = useState(null);
  const [users, setUsers] = useState([]);
  const [orders, setOrders] = useState([]);

  useEffect(() => {
    if (admin) {
      fetchData();
    }
  }, [admin]);

  const fetchData = async () => {
    // Mock data since endpoints not implemented
    setUsers([{ id: 1, username: 'testuser', role: 'passenger' }]);
    setOrders([{ id: 1, client_id: 1, status: 'PENDING' }]);
  };

  return (
    <div className="App">
      <header className="App-header">
        <h1>Admin Panel</h1>
        {!admin ? <Auth setAdmin={setAdmin} /> : <AdminDashboard users={users} orders={orders} />}
      </header>
    </div>
  );
}

function Auth({ setAdmin }) {
  const handleLogin = () => {
    setAdmin({ id: 3, username: 'admin', role: 'admin' });
  };

  return (
    <div>
      <h2>Admin Login</h2>
      <button onClick={handleLogin}>Login as Admin</button>
    </div>
  );
}

function AdminDashboard({ users, orders }) {
  return (
    <div>
      <h2>Dashboard</h2>
      <div>
        <h3>Users</h3>
        <ul>
          {users.map(user => <li key={user.id}>{user.username} - {user.role}</li>)}
        </ul>
      </div>
      <div>
        <h3>Orders</h3>
        <ul>
          {orders.map(order => <li key={order.id}>Order {order.id} - {order.status}</li>)}
        </ul>
      </div>
    </div>
  );
}

export default App;