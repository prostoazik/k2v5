import React, {useEffect, useState} from 'react'

export default function DriversList(){
  const [drivers, setDrivers] = useState([])
  const [name, setName] = useState('')
  const [phone, setPhone] = useState('')
  const [delta, setDelta] = useState(0)
  const [selected, setSelected] = useState(null)

  useEffect(()=>{ fetchDrivers() }, [])

  async function fetchDrivers(){
    try{
      const res = await fetch('http://localhost:8080/drivers')
      const data = await res.json()
      setDrivers(Array.isArray(data)?data:[])
    }catch(e){ console.error(e) }
  }

  async function createDriver(){
    try{
      const res = await fetch('http://localhost:8080/drivers', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name, phone, wallet:0})})
      if(!res.ok) throw new Error('create failed')
      setName('')
      setPhone('')
      fetchDrivers()
    }catch(e){ console.error(e); alert('Error creating') }
  }

  async function modifyWallet(id){
    try{
      const res = await fetch(`http://localhost:8080/drivers/${id}/wallet`, {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({delta: Number(delta)})})
      if(!res.ok) throw new Error('wallet failed')
      setDelta(0)
      fetchDrivers()
    }catch(e){ console.error(e); alert('Error updating wallet') }
  }

  return (
    <div>
      <div style={{marginBottom:10}}>
        <input placeholder="Driver name" value={name} onChange={e=>setName(e.target.value)} />
        <input placeholder="Phone" value={phone} onChange={e=>setPhone(e.target.value)} style={{marginLeft:8}} />
        <button onClick={createDriver} style={{marginLeft:8}}>Create</button>
      </div>

      <div style={{display:'flex', gap:8}}>
        <div style={{flex:1}}>
          <table style={{width:'100%'}}>
            <thead><tr><th>ID</th><th>Name</th><th>Phone</th><th>Wallet</th><th>Actions</th></tr></thead>
            <tbody>
              {drivers.map(d=> (
                <tr key={d.id||d.driver_id}>
                  <td>{d.id||d.driver_id}</td>
                  <td>{d.name}</td>
                  <td>{d.phone||'-'}</td>
                  <td>{d.wallet||0}</td>
                  <td>
                    <button onClick={()=>setSelected(d)}>Edit</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div style={{width:240}}>
          <h4>Edit Wallet</h4>
          {selected ? (
            <div>
              <div>ID: {selected.id||selected.driver_id}</div>
              <div>Name: {selected.name}</div>
              <div style={{marginTop:8}}>
                <input type="number" value={delta} onChange={e=>setDelta(e.target.value)} />
                <button onClick={()=>modifyWallet(selected.id||selected.driver_id)} style={{marginLeft:6}}>Apply</button>
                <button onClick={()=>setSelected(null)} style={{marginLeft:6}}>Close</button>
              </div>
            </div>
          ) : <div>Select a driver to edit wallet</div>}
        </div>
      </div>
    </div>
  )
}
