// Browser-native WebAuthn serialization keeps the authenticator's private key on device.
export const supportsKeys = Boolean(window.isSecureContext && location.hostname!=='127.0.0.1' &&
 window.PublicKeyCredential?.parseCreationOptionsFromJSON &&
 window.PublicKeyCredential?.parseRequestOptionsFromJSON && PublicKeyCredential.prototype.toJSON)

export async function useKey(api, action, fields, keyId) {
 const {password,otp,name}=fields
 if(action==='removeKey')return api('passkeys/'+keyId+'/remove',{password,otp})
 const register=action==='addKey'
 const org=fields.org?.trim().toLowerCase()
 const options=register?await api('passkeys/register',{password,otp}):await api('passkeys/start',{org})
 let credential
 try{
  const result=register?await navigator.credentials.create({publicKey:PublicKeyCredential.parseCreationOptionsFromJSON(options)}):
    await navigator.credentials.get({publicKey:PublicKeyCredential.parseRequestOptionsFromJSON(options)})
  credential=result.toJSON()
 }catch(e){
  if(e.name==='InvalidStateError')throw Error('This passkey is already registered.')
  throw Error('The passkey prompt could not be completed. Retry or sign in with your password.')
 }
 return register?api('passkeys/save',{name,credential}):api('passkeys/finish',{org,credential,otp})
}
