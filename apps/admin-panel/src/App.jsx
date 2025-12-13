import React from 'react'
import DriversList from './DriversList'
import ZoneEditor from './ZoneEditor'

export default function App(){
  return (
    <div style={{display:'flex', gap:20, padding:20}}>
      <div style={{flex:1}}>
        <h2>Drivers</h2>
        <DriversList />
      </div>
      <div style={{flex:2}}>
        <h2>Zones / Tariffs</h2>
        <ZoneEditor />
      </div>
    </div>
  )
}
