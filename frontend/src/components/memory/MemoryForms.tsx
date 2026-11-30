import { useState } from 'react'
import { Link } from 'react-router-dom'

export const categories = ['knowledge','preference','project','semantic','episodic']
export type Project = {id:string;name:string;description?:string}
export type Memory = {id:string; project_id:string|null; content:string; category:string; pinned:boolean; source_type:string;
  source_id?:string; evidence?:string; sources?:{type:string;id:string;excerpt:string|null;title?:string|null}[]; active?:boolean;
  created_at:string; importance:number; confidence:number;subject:string|null;predicate:string|null;object:string|null}

export function SourceOrigin({kind,id,title}:{kind:string;id?:string|null;title?:string|null}){
  if(title===null)return <span>{kind} source unavailable</span>
  if (!id || !['document','conversation','project','memory'].includes(kind)) return <span>{kind==='user'?'User-created':kind}</span>
  const path={document:'/library?document=',conversation:'/chats?conversation=',memory:'/memory?memory=',project:'/memory?project='}[kind]
  return <Link to={path+id}>{title??('Open '+kind)}</Link>
}

export function MemoryEditor({memory,projects,onSave,onCancel}:{memory:Memory;projects:Project[];onSave:(v:Partial<Memory>)=>Promise<void>;onCancel:()=>void}){
  const [content,setContent]=useState(memory.content),[category,setCategory]=useState(memory.category)
  const [project,setProject]=useState(memory.project_id??''),[busy,setBusy]=useState(false)
  return <form aria-label="Edit memory" onSubmit={async e=>{e.preventDefault();setBusy(true)
    try{await onSave({content:content.trim(),category,project_id:project||null})}finally{setBusy(false)}}}>
    <fieldset disabled={busy}><legend>Edit memory</legend>
      <label>Memory content<textarea autoFocus required minLength={3} maxLength={2000} value={content} onChange={e=>setContent(e.target.value)}/></label>
      <label>Memory category<select value={category} onChange={e=>setCategory(e.target.value)}>{categories.map(c=><option key={c}>{c}</option>)}</select></label>
      <label>Assigned project<select value={project} onChange={e=>setProject(e.target.value)}><option value="">Unassigned</option>
        {projects.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      <p><SourceOrigin kind={memory.source_type} id={memory.source_id}/> · Confidence {Math.round(100*memory.confidence)}%</p>
      {memory.evidence&&<blockquote>{memory.evidence}</blockquote>}
      <button disabled={content.trim().length<3}>{busy?'Saving…':'Save changes'}</button> <button type="button" onClick={onCancel}>Cancel</button>
    </fieldset></form>
}

export function ProjectEditor({project,onCancel,onSave}:{project?:Project;onCancel:()=>void;onSave:(name:string,description:string)=>Promise<void>}){
  const [name,setName]=useState(project?.name??''),[description,setDescription]=useState(project?.description??''),[busy,setBusy]=useState(false)
  return <form aria-label="Edit project" onSubmit={async e=>{e.preventDefault();setBusy(true);try{await onSave(name.trim(),description.trim())}finally{setBusy(false)}}}>
    <label>Project name<input autoFocus required maxLength={120} value={name} onChange={e=>setName(e.target.value)}/></label>
    <label>Description<textarea maxLength={2000} value={description} onChange={e=>setDescription(e.target.value)}/></label>
    <button disabled={busy||!name.trim()}>Save project</button><button type="button" onClick={onCancel}>Cancel</button></form>
}

export function TextForm({label,initial='',onSave,onCancel,max=120}:{label:string;initial?:string;onSave:(s:string)=>Promise<void>;onCancel:()=>void;max?:number}){
  const [value,setValue]=useState(initial),[busy,setBusy]=useState(false)
  return <form onSubmit={async e=>{e.preventDefault();setBusy(true);try{await onSave(value.trim())}finally{setBusy(false)}}}>
    <label>{label}<input required autoFocus maxLength={max} value={value} onChange={e=>setValue(e.target.value)}/></label>
    <button disabled={busy||!value.trim()}>{busy?'Saving…':'Save'}</button> <button type="button" onClick={onCancel}>Cancel</button></form>
}

