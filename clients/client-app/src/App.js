import React, { useState } from 'react';
import axios from 'axios';
import './App.css';

function App() {
  const [user, setUser] = useState(null);
  const [order, setOrder] = useState(null);

  return (
    <div className="App">
      <header className="App-header">
        <h1>Taxi Client App</h1>
        {!user ? <Auth setUser={setUser} /> : <Dashboard user={user} setOrder={setOrder} order={order} />}
      </header>
    </div>
  );
}

function Auth({ setUser }) {
  const [isLogin, setIsLogin] = useState(true);
  const [form, setForm] = useState({ username: '', email: '', role: 'passenger' });

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (isLogin) {
      // Assume login by email or something, but since no login endpoint, just set user
      setUser({ id: 1, username: form.username, role: 'passenger' });
    } else {
      try {
        const res = await axios.post('/users', form);
        setUser(res.data);
      } catch (err) {
        alert('Error creating user');
      }
    }
  };

  return (
    <div>
      <button onClick={() => setIsLogin(!isLogin)}>{isLogin ? 'Switch to Register' : 'Switch to Login'}</button>
      <form onSubmit={handleSubmit}>
        <input placeholder="Username" value={form.username} onChange={(e) => setForm({...form, username: e.target.value})} required />
        {!isLogin && <input placeholder="Email" value={form.email} onChange={(e) => setForm({...form, email: e.target.value})} required />}
        {!isLogin && <select value={form.role} onChange={(e) => setForm({...form, role: e.target.value})}>
          <option value="passenger">Passenger</option>
        </select>}
        <button type="submit">{isLogin ? 'Login' : 'Register'}</button>
      </form>
    </div>
  );
}

function Dashboard({ user, setOrder, order }) {
  const [start, setStart] = useState({ address: '', lat: '', lng: '' });
  const [end, setEnd] = useState({ address: '', lat: '', lng: '' });

  const handleOrder = async () => {
    try {
      const res = await axios.post('/orders', {
        client_id: user.id,
        start_location: { address: start.address, latitude: parseFloat(start.lat), longitude: parseFloat(start.lng) },
        end_location: { address: end.address, latitude: parseFloat(end.lat), longitude: parseFloat(end.lng) }
      });
      setOrder(res.data);
    } catch (err) {
      alert('Error creating order');
    }
  };

  return (
    <div>
      <h2>Welcome, {user.username}</h2>
      {!order ? (
        <div>
          <h3>Order Taxi</h3>
          <div>
            <h4>Start Location</h4>
            <input placeholder="Address" value={start.address} onChange={(e) => setStart({...start, address: e.target.value})} />
            <input placeholder="Lat" value={start.lat} onChange={(e) => setStart({...start, lat: e.target.value})} />
            <input placeholder="Lng" value={start.lng} onChange={(e) => setStart({...start, lng: e.target.value})} />
          </div>
          <div>
            <h4>End Location</h4>
            <input placeholder="Address" value={end.address} onChange={(e) => setEnd({...end, address: e.target.value})} />
            <input placeholder="Lat" value={end.lat} onChange={(e) => setEnd({...end, lat: e.target.value})} />
            <input placeholder="Lng" value={end.lng} onChange={(e) => setEnd({...end, lng: e.target.value})} />
          </div>
          <button onClick={handleOrder}>Order Taxi</button>
        </div>
      ) : (
        <div>
          <h3>Order Status</h3>
          <p>ID: {order.id}</p>
          <p>Status: {order.status}</p>
          <p>Start: {order.start_location}</p>
          <p>End: {order.end_location}</p>
        </div>
      )}
    </div>
  );
}

export default App;