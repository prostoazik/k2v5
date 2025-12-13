import React, {useState} from 'react'
import { View, Text, TextInput, Button } from 'react-native'

export default function App(){
  const [from, setFrom] = useState('')
  const [to, setTo] = useState('')

  return (
    <View style={{flex:1, padding:20, marginTop:50}}>
      <Text>Client App (Expo) — Map placeholder</Text>
      <TextInput placeholder="From" value={from} onChangeText={setFrom} style={{borderWidth:1, padding:8, marginVertical:8}} />
      <TextInput placeholder="To (optional)" value={to} onChangeText={setTo} style={{borderWidth:1, padding:8, marginVertical:8}} />
      <Button title="Where am I" onPress={()=>alert('Geolocation placeholder')} />
      <View style={{height:20}} />
      <Button title="Request Ride" onPress={()=>alert('Request placeholder')} />
    </View>
  )
}
