import React, {useEffect,useRef,useState} from 'react';
import {createRoot} from 'react-dom/client';
import './style.css';

const EXAMPLE = 'https://www.youtube.com/watch?v=UgChJuTqxXw';
const QUICK = [
  {label:'Summarize', question:'Summarize this video in 2–3 sentences.'},
  {label:'Key takeaways', question:'What are the main takeaways from this video?'},
  {label:'Find a moment', question:null},
];
const MARK = /\[(\d{2,}:\d{2})\]\(https:\/\/www\.youtube\.com\/watch\?v=([-\w]{11})&t=(\d+)s\)/g;
const stamp = s => Math.floor(s/60)+':'+String(s%60).padStart(2,'0');
function Icon({name,size=20}) {
 const paths={logo:'M6 5h12a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2Zm4 4 5 3-5 3V9Z',link:'M10 13a4 4 0 0 0 6 0l3-3a4 4 0 0 0-6-6l-2 2m3 5a4 4 0 0 0-6 0l-3 3a4 4 0 0 0 6 6l2-2',mic:'M12 3a3 3 0 0 0-3 3v6a3 3 0 0 0 6 0V6a3 3 0 0 0-3-3Zm-6 9a6 6 0 0 0 12 0m-6 6v3m-3 0h6',send:'M12 19V5m-6 6 6-6 6 6',chat:'M5 5h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H9l-5 4V7a2 2 0 0 1 1-2Z',close:'m6 6 12 12M18 6 6 18',play:'m9 5 11 7-11 7V5Z'};
 return <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>;
}
const PREVIEW_API=(import.meta.env.VITE_PREVIEW_API||'').replace(/\/$/,'');
async function post(path,body){
 const headers={'Content-Type':'application/json'};
 const res=await fetch(PREVIEW_API+path,{method:'POST',headers,body:JSON.stringify(body)});

 if(!res.ok){const info=await res.json().catch(()=>({}));throw Object.assign(Error(info.error||'The app could not complete the request.'),{code:info.code});}
 return res;
}
async function readStream(res,onEvent){
 const reader=res.body.getReader(), dec=new TextDecoder(); let buffer='', ended=false;
 try{
  for(;;){const {done,value}=await reader.read(); if(done)break;
   buffer+=dec.decode(value,{stream:true});const lines=buffer.split('\n');buffer=lines.pop();
   for(const line of lines){if(!line.trim())continue;const item=JSON.parse(line);if(item.type==='error')throw Error(item.error);if(item.type==='done')ended=true;onEvent(item);}
  }
 }finally{reader.releaseLock();}
 if(!ended)throw Error('The answer stream ended early. Try your question again.');
}
function Answer({text,id,jump}){
 let pos=0;const parts=[];
 for(const m of text.matchAll(MARK)){
  parts.push(text.slice(pos,m.index));pos=m.index+m[0].length;
  parts.push(m[2]===id?<button type="button" className="time" key={m.index} onClick={()=>jump(Number(m[3]))}>{m[1]}</button>:m[1]);
 }
 parts.push(text.slice(pos));return parts;
}
function App(){
 const [url,setUrl]=useState(''),[video,setVideo]=useState(null),[loading,setLoading]=useState(false),[loadError,setLoadError]=useState('');
 const [turns,setTurns]=useState([]),[question,setQuestion]=useState(''),[waiting,setWaiting]=useState(false);
 const [voice,setVoice]=useState(null),[voicePending,setVoicePending]=useState(false),[voiceError,setVoiceError]=useState('');
 const [manualVideo,setManualVideo]=useState(''),[transcript,setTranscript]=useState('');
 const [findMode,setFindMode]=useState(false),[seek,setSeek]=useState({seconds:0,seq:0,play:false,excerpt:null}), scroller=useRef(null), composer=useRef(null), videoPanel=useRef(null), busy=useRef(false);
 useEffect(()=>{
  if(!video)return;
  let active=true;
  setVoicePending(true);
  post('/api/voice',{session:video.session}).then(r=>r.json()).then(room=>{if(active)setVoice(room.url);})
   .catch(e=>{if(active)setVoiceError(e.message);}).finally(()=>{if(active)setVoicePending(false);});
  return ()=>{active=false;};
 },[video]);
 useEffect(()=>{if(scroller.current)scroller.current.scrollTop=scroller.current.scrollHeight;},[turns,waiting]);
 async function load(value,pasted){
  if(busy.current)return;
  if(pasted===undefined){setManualVideo('');setTranscript('');}
  busy.current=true;setLoading(true);setLoadError('');setVoice(null);setVoicePending(false);setVoiceError('');setVideo(null);setTurns([]);setQuestion('');setFindMode(false);setSeek({seconds:0,seq:0,play:false,excerpt:null});
  try{const res=await post('/api/video',pasted===undefined?{url:value}:{url:value,transcript:pasted});setVideo(await res.json());setManualVideo('');setTranscript('');}
  catch(e){setLoadError(e.message);if(e.code==='TRANSCRIPT_UNAVAILABLE')setManualVideo(value);}finally{busy.current=false;setLoading(false);}
 }
 async function ask(value){
  const q=value.trim();if(!q||!video||busy.current)return;
  busy.current=true;setWaiting(true);setQuestion('');setFindMode(false);
  setTurns(t=>[...t,{question:q,text:'',sources:[],status:'pending'}]);
  const last=patch=>setTurns(t=>[...t.slice(0,-1),{...t.at(-1),...patch}]);
  try{
   await readStream(await post('/api/chat',{session:video.session,question:q}), data=>{
     if(data.type==='text')last({text:data.text});else if(data.type==='done')last({...data,status:'done'});
   });
  }catch(e){last({error:e.message,status:'error'});}
  finally{busy.current=false;setWaiting(false);composer.current?.focus();}
 }
 async function retryVoice(){
  if(!video||voicePending)return;
  setVoicePending(true);setVoiceError('');
  try{const res=await post('/api/voice',{session:video.session});setVoice((await res.json()).url);}
  catch(e){setVoiceError(e.message);}finally{setVoicePending(false);}
 }
 function quick(item){
  if(item.question){ask(item.question);return;}
  setFindMode(true);composer.current?.focus();
 }
 function jump(seconds,excerpt){
  const matching = turns.flatMap(t=>t.sources).find(x=>x.seconds===seconds);
  setSeek(s=>({seconds,seq:s.seq+1,play:true,excerpt:excerpt||matching?.excerpt||null})); if(matchMedia('(max-width: 850px)').matches)videoPanel.current?.scrollIntoView({block:'start',behavior:'smooth'});
 }
 return <div className={"app"+(video?" loaded":"")}>
  <header className="header"><div className="brand"><span className="logo"><Icon name="logo"/></span><span>YouTube AI Summarizer</span></div><div className="local"><i/> Local workspace</div></header>
  <main>
   {!video&&<section className="intro"><h1>YouTube AI Summarizer</h1><p>Paste a YouTube link. Ask questions. Skip the full video.</p></section>}
   <form className="load" onSubmit={e=>{e.preventDefault();load(url);}}>
    <label htmlFor="url" className="inputwrap"><Icon name="link"/><input id="url" type="text" inputMode="url" placeholder="Paste a YouTube link" maxLength={2048} value={url} onChange={e=>setUrl(e.target.value)} required aria-label="YouTube link"/></label>
    <button className="primary" type="submit" disabled={loading||waiting||!url.trim()}>{loading?'Indexing captions…':video?'Load another video':'Load video'}</button>
   </form>
   <div className="loadstatus" aria-live="polite">{loadError?<span className="error">{loadError}</span>:loading?'Preparing the transcript. Chat unlocks when indexing finishes.':video?<span className="ready"><i/>{video.chunks} transcript chunks indexed</span>:<button className="textbutton" disabled={loading} onClick={()=>{setUrl(EXAMPLE);load(EXAMPLE);}}>Try the demo video</button>}</div>
   {manualVideo&&!video&&<form className="panel transcript-fallback" onSubmit={e=>{e.preventDefault();load(manualVideo,transcript);}}>
    <h2>Paste the YouTube transcript</h2>
    <p>Open Show transcript on YouTube, then paste the text here. Keep timestamps if you want clickable citations.</p>
    <textarea aria-label="YouTube transcript" rows={7} maxLength={60000} value={transcript} onChange={e=>setTranscript(e.target.value)} required/>
    <button className="primary" type="submit" disabled={loading||transcript.trim().length<32}>{loading?'Indexing transcript…':'Index pasted transcript'}</button>
   </form>}
   <div className="workspace">
    <section className="panel watch" ref={videoPanel} aria-label="Video and voice">
     <div className="head"><div><h2>Video</h2></div><span className="pill">YouTube</span></div>
     {video?<iframe className="player" key={video.id+':'+seek.seq} title="YouTube video player" src={'https://www.youtube-nocookie.com/embed/'+video.id+'?start='+seek.seconds+(seek.play?'&autoplay=1':'')} allow="autoplay; encrypted-media; picture-in-picture" referrerPolicy="strict-origin-when-cross-origin" allowFullScreen/>:
     <div className="videoempty"><span><Icon name="play" size={30}/></span><strong>Your video goes here</strong><small>Load a YouTube link to get started.</small></div>}
     {seek.play&&<aside className="active-caption" aria-live="polite" aria-label="Selected caption">
      <strong>Selected caption <span>{stamp(seek.seconds)}</span></strong>
      <p>{seek.excerpt||'The player jumped to this timestamp.'}</p>
     </aside>}
     {video&&<div className="voice">
      {voicePending&&<p role="status">Preparing live voice…</p>}
      {voiceError&&<><p className="error" role="alert">{voiceError}</p><button className="secondary" onClick={retryVoice}>Retry live voice</button></>}
      {voice&&<iframe className="voiceframe" title="Live voice conversation controls" src={voice+"?compact=1"} allow="microphone; autoplay" referrerPolicy="no-referrer"/>}
     </div>}
    </section>
    <section className="panel chat" aria-label="Transcript chat">
     <div className="head"><div><h2>Ask the transcript</h2></div><span className="pill">English answers</span></div>
     <div className="messages" ref={scroller} role="log" aria-label="Conversation" aria-live="polite">
     {turns.length===0&&<div className="welcome"><span className="chatmark"><Icon name="chat" size={25}/></span><h3>{video?'What would you like to know?':'Start with a video'}</h3><p>{video?'Ask your own question or try one of these.':'Chat and live voice become available once the captions are ready.'}</p>{video&&<div className="quick">{QUICK.map(item=><button key={item.label} onClick={()=>quick(item)}>{item.label}</button>)}</div>}</div>}
     {turns.map((t,i)=><div className="turn" key={i}><div className="userbubble">{t.question}</div><div className="reply"><span className="replyname">Video answer</span>
      {t.text?<div className="answer"><Answer text={t.text} id={video.id} jump={jump}/></div>:t.status==='pending'?<p className="muted">Reading the transcript…</p>:null}
      {t.error&&<p className="error" role="alert">{t.error}</p>}{t.sampled&&<p className="muted">Overview based on sampled captions.</p>}
      {!!t.sources.length&&<details><summary>Transcript sources ({t.sources.length})</summary>{t.sources.map((s,j)=><div className={"excerpt"+(seek.play&&seek.seconds===s.seconds?" selected-excerpt":"")} key={j}><button className="time" aria-pressed={seek.play&&seek.seconds===s.seconds} onClick={()=>jump(s.seconds,s.excerpt)}>{stamp(s.seconds)}</button><span>{s.excerpt}</span></div>)}</details>}
     </div></div>)}
     </div>
     {findMode&&<div className="find-help" role="status">Enter a topic or phrase to find the timestamp.</div>}
     <form className="composer" onSubmit={e=>{e.preventDefault();ask(question);}}><input ref={composer} maxLength={1500} aria-label="Ask about this video" placeholder={video?(findMode?'Find where the speaker mentions…':'Ask anything about this video…'):'Load a video to start chatting'} value={question} disabled={!video||waiting} onChange={e=>setQuestion(e.target.value)}/><button className="primary send" type="submit" aria-label="Send question" disabled={!video||waiting||!question.trim()}><Icon name="send"/></button></form>
     <div className="chatfoot">Answers are based on captions, not what’s shown on screen.</div>
    </section>
   </div>
  </main><footer>YOUTUBE AI SUMMARIZER</footer>
 </div>;
}
createRoot(document.getElementById('root')).render(<App/>);
