import {afterEach,expect,it,vi} from 'vitest'
import {cleanup,fireEvent,render,screen,waitFor} from '@testing-library/react'
import Recorder from './Recorder'
afterEach(()=>{cleanup();vi.restoreAllMocks();vi.unstubAllGlobals()})
it('requests a microphone only on click, pauses/resumes and closes the input on stop',async()=>{
  const stopTrack=vi.fn(),onRecording=vi.fn(),onError=vi.fn(),getUserMedia=vi.fn(async()=>({getTracks:()=>[{stop:stopTrack}]}))
  Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia},configurable:true})
  class RecorderMock{
    static isTypeSupported(){return true}
    state='inactive';mimeType='audio/webm';ondataavailable:((event:{data:Blob})=>void)|null=null;onstop:(()=>void)|null=null;onerror:(()=>void)|null=null
    start(){this.state='recording'}pause(){this.state='paused'}resume(){this.state='recording'}
    stop(){this.state='inactive';this.ondataavailable?.({data:new Blob(['fixture recording'])});this.onstop?.()}
  }
  class ContextMock{close(){return Promise.resolve()}createAnalyser(){return {fftSize:1024,frequencyBinCount:512,getByteTimeDomainData:()=>{}}}createMediaStreamSource(){return {connect:()=>{}}}}
  vi.stubGlobal('MediaRecorder',RecorderMock);vi.stubGlobal('AudioContext',ContextMock)
  vi.spyOn(HTMLCanvasElement.prototype,'getContext').mockReturnValue(null)
  render(<Recorder onRecording={onRecording} onError={onError}/>)
  expect(getUserMedia).not.toHaveBeenCalled()
  fireEvent.click(screen.getByRole('button',{name:'Record my voice'}));await screen.findByText('Recording')
  fireEvent.click(screen.getByRole('button',{name:'Pause'}));expect(screen.getByText('Paused')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button',{name:'Resume'}));expect(screen.getByText('Recording')).toBeInTheDocument()
  fireEvent.click(screen.getByRole('button',{name:'Stop & preview'}))
  await waitFor(()=>expect(onRecording).toHaveBeenCalledOnce())
  expect(onRecording.mock.calls[0][0]).toBeInstanceOf(File)
  expect(stopTrack).toHaveBeenCalledOnce();expect(onError).not.toHaveBeenCalled()
})
it('explains a denied microphone without leaving a recording active',async()=>{
  Object.defineProperty(navigator,'mediaDevices',{value:{getUserMedia:vi.fn().mockRejectedValue(new Error('Permission denied'))},configurable:true})
  vi.stubGlobal('MediaRecorder',class {})
  const onError=vi.fn();render(<Recorder onRecording={vi.fn()} onError={onError}/>)
  fireEvent.click(screen.getByRole('button',{name:'Record my voice'}))
  await waitFor(()=>expect(onError).toHaveBeenCalledWith('Permission denied'))
  expect(screen.getByRole('button',{name:'Record my voice'})).toBeEnabled()
})
