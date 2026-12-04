export async function api<T>(path:string, method='GET', body?:unknown):Promise<T> {
  const multipart = body instanceof FormData
  const response = await fetch('/api'+path,{method,headers:{'X-Voice-Studio':'local',...(!multipart && body!==undefined?{'Content-Type':'application/json'}:{})},body:body===undefined?undefined:multipart?body:JSON.stringify(body)})
  if(!response.ok){
    const error = await response.json().catch(()=>({detail:'The local server returned an error.'}))
    throw new Error(typeof error.detail==='string'?error.detail:Array.isArray(error.detail)?error.detail.map((e:{msg:string})=>e.msg).join('; '):'Request failed.')
  }
  return response.json()
}
export type Reference = {id:string;name:string;duration:number;sample_rate:number;size:number;warnings:string[];processed:boolean;processed_duration?:number;profile_id:string|null}
export type Profile = {id:string;name:string;created_at:string;reference_ids:string[];active_reference:string;languages:string[];references:Reference[]}
export type Language = 'en'|'te'|'hi'
export const languageNames:Record<Language,string> = {en:'English',te:'Telugu · తెలుగు',hi:'Hindi · हिंदी'}
export type Cleanup = 'off'|'balanced'|'strong'
export type Settings = {language:Language;cleanup?:Cleanup;speed:number;expressiveness:number;cfg_weight:number;sentence_pause:number;paragraph_pause:number;seed:number;normalize:boolean}
export type Chunk = {index:number;text:string;paragraph:number;status:string;duration:number|null;error:string|null}
export type Job = {cleaned_from?:string;cleanup_version?:number;kind?:'conversion'|'tenglish'|'hinglish';source_name?:string;source_duration?:number;id:string;script:string;profile_id:string;profile_name:string;created_at:string;status:string;chunks:Chunk[];settings:Settings;duration:number|null;sample_rate?:number;error:string|null;eta_seconds:number|null;progress:number;completed_chunks:number;total_chunks:number;audio_url:string|null;model:string}
export type Health = {status:string;model:string;model_state:string;model_error:string|null;device:string|null;model_downloaded:boolean;active_language?:Language;models?:Record<Language|'conversion',{model:string;downloaded:boolean;state:string;error:string|null}>;ffmpeg:boolean;data_directory:string;gpu:{gpu:string;cuda_available:boolean;cuda_runtime:string;torch:string;cuda_matrix_smoke:boolean}|null}
export const activeStates = ['queued','loading','generating','assembling','cancelling']
export const defaults:Settings = {language:'en',cleanup:'balanced',speed:1,expressiveness:.5,cfg_weight:.5,sentence_pause:.25,paragraph_pause:.7,seed:42,normalize:true}
export const formatTime = (seconds:number) => `${Math.floor(seconds/60)}:${Math.floor(seconds%60).toString().padStart(2,'0')}`
