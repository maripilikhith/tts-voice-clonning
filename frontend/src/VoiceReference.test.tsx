import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import VoiceReference from './VoiceReference'
vi.mock('./AudioPlayer',()=>({default:()=> <div>Audio waveform</div>}))
afterEach(()=>{cleanup();vi.unstubAllGlobals()})
it('uploads, processes a trim, requires consent, and saves a reusable profile',async()=>{
  const requests: {url:string;body:unknown}[]=[]
  const onSaved=vi.fn(async()=>{}),onSelect=vi.fn(),onError=vi.fn()
  vi.stubGlobal('fetch',vi.fn(async(url:string,options:RequestInit)=>{requests.push({url,body:options.body});return {ok:true,json:async()=>url==='/api/references'?{id:'abc',name:'my-voice.wav',duration:12,sample_rate:48000,size:10000,warnings:['Clipping detected.'],processed:false}:url==='/api/profiles'?{id:'profile-one'}:{processed:true}}}))
  render(<VoiceReference profiles={[]} selected="" onSelect={onSelect} onSaved={onSaved} onError={onError}/>)
  fireEvent.change(screen.getByLabelText('Choose voice audio file'),{target:{files:[new File(['audio fixture'],'my-voice.wav',{type:'audio/wav'})]}})
  await screen.findByText('my-voice.wav')
  expect(screen.getByText('Clipping detected.')).toBeInTheDocument()
  expect(screen.getByRole('button',{name:'Save voice profile'})).toBeDisabled()
  fireEvent.click(screen.getByRole('checkbox',{name:/This is my voice/}))
  fireEvent.click(screen.getByRole('button',{name:'Save voice profile'}))
  await waitFor(()=>expect(onSaved).toHaveBeenCalled())
  expect(onSelect).toHaveBeenCalledWith('profile-one')
  expect(requests.map(r=>r.url)).toEqual(['/api/references','/api/references/abc/process','/api/profiles'])
  expect(JSON.parse(requests[1].body as string)).toMatchObject({start:0,end:12})
  expect(JSON.parse(requests[2].body as string)).toMatchObject({reference_ids:['abc'],consent:true})
  expect(onError).not.toHaveBeenCalled()
})
