import React, {useState} from 'react'
import { View, Text, Switch, Button } from 'react-native'

export default function App(){
  const [online, setOnline] = useState(false)

  return (
    <View style={{flex:1, padding:20, marginTop:50}}>
      <Text>Driver App (Expo)</Text>
      <View style={{flexDirection:'row', alignItems:'center', marginVertical:10}}>
        <Text style={{marginRight:10}}>On duty</Text>
        <Switch value={online} onValueChange={setOnline} />
      </View>
      <Button title="Accept Order (placeholder)" onPress={()=>alert('Accept placeholder')} />
    </View>
  )
}
