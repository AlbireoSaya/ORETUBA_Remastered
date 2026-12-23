//! NP1.539 software pixels, anchored to original 416030/4177B0 and
//! 40DEE0. The caller owns bitmap lifetime and generation validation.
use super::wave_graph::Bitmap;

fn pixel(bitmap:&Bitmap,x:i64,y:i64)->[u8;4]{
    if x<0 || y<0 || x>=bitmap.width as i64 || y>=bitmap.height as i64{return [0;4];}
    let at=(y as usize*bitmap.width as usize+x as usize)*4;
    bitmap.pixels[at..at+4].try_into().unwrap()
}

pub(crate) fn backf(primary:&Bitmap,secondary:Option<&Bitmap>,primary_xy:[i32;2],secondary_xy:[i32;2],strength:i32,width:u32,height:u32)->Vec<u8>{
    let mut out=vec![0;width as usize*height as usize*4];
    for y in 0..height{for x in 0..width{
        let p=pixel(primary,x as i64+primary_xy[0]as i64,y as i64+primary_xy[1]as i64);
        let q=secondary.map(|b|pixel(b,x as i64+secondary_xy[0]as i64,y as i64+secondary_xy[1]as i64)).unwrap_or([0;4]);
        let at=(y as usize*width as usize+x as usize)*4;
        if strength==0{out[at..at+4].copy_from_slice(&p);}
        else if strength==256{out[at..at+4].copy_from_slice(&q);}
        else{
            for c in 0..3{out[at+c]=(((256-strength)*p[c]as i32+strength*q[c]as i32)>>8)as u8;}
            out[at+3]=p[3];
        }
    }}out
}

fn byte_pixel(bytes:&[u8],offset:i64)->[u8;4]{
    if offset<0 || offset.checked_add(4).is_none_or(|end|end>bytes.len()as i64){return [0;4];}
    bytes[offset as usize..offset as usize+4].try_into().unwrap()
}

pub(crate) fn ripple(background:&Bitmap,map:&Bitmap,samples:&[[i16;2]],interpolate:bool)->Result<Vec<u8>,String>{
    let mut out=vec![0;background.pixels.len()];let stride=background.width as i64*4;
    for (i,vector)in map.pixels.chunks_exact(6).enumerate(){
        let vx=i16::from_le_bytes([vector[0],vector[1]])as i32;
        let vy=i16::from_le_bytes([vector[2],vector[3]])as i32;
        let phase=u16::from_le_bytes([vector[4],vector[5]])as usize;
        let amplitude=samples.get(phase).ok_or_else(||format!("radial phase {phase} exceeds copied wave window"))?;
        let px=vx*amplitude[0]as i32;let py=vy*amplitude[1]as i32;
        let address=i as i64*4+(px>>16)as i64*4+(py>>16)as i64*stride;
        let at=i*4;
        if !interpolate{out[at..at+4].copy_from_slice(&byte_pixel(&background.pixels,address));continue;}
        let fx=(px>>12)&15;let fy=(py>>12)&15;
        let p=byte_pixel(&background.pixels,address);let q=byte_pixel(&background.pixels,address+4);
        let r=byte_pixel(&background.pixels,address+stride);let s=byte_pixel(&background.pixels,address+stride+4);
        for c in 0..4{
            let top=((16-fx)*p[c]as i32+fx*q[c]as i32)>>4;
            let bottom=((16-fx)*r[c]as i32+fx*s[c]as i32)>>4;
            out[at+c]=(((16-fy)*top+fy*bottom)>>4)as u8;
        }
    }Ok(out)
}

/// Differential consumer of fixed original-PE observations, not a second
/// implementation of the predictor used by the guest harness.
pub(crate) fn probe(args:&[String])->Result<(),String>{
    use super::*;
    let read=|flag:&str|->Result<JsonValue,String>{
        let raw=fs::read(arg_value(args,flag)?).map_err(|e|e.to_string())?;
        let value:JsonValue=serde_json::from_slice(&raw).map_err(|e|e.to_string())?;
        if value["passed"]!=true || value["exe_sha256"]!="515fec974f336afaedb24e597a06000893c354c84eac2d7f169b45e728c9912d"{return Err("original raster oracle identity mismatch".into());}Ok(value)
    };
    let back=read("--backf-oracle")?;let rip=read("--ripple-oracle")?;
    let bitmap=|pixels:&JsonValue|->Result<Bitmap,String>{
        let mut bytes=Vec::new();for p in pixels.as_array().ok_or("source pixel array absent")?{
            bytes.extend_from_slice(&(p.as_u64().ok_or("source pixel invalid")?as u32).to_le_bytes());
        }if bytes.len()!=48{return Err("source oracle dimensions".into());}
        Ok(Bitmap{width:4,height:3,format:1,bpp:4,pixels:bytes,initialized:true,generation:1,auxiliary:[-1,-1]})
    };
    let compare=|name:&str,output:Vec<u8>,expected:&JsonValue|->Result<JsonValue,String>{
        let actual:Vec<u32>=output.chunks_exact(4).map(|p|u32::from_le_bytes(p.try_into().unwrap())).collect();
        let expected:Vec<u32>=expected.as_array().ok_or("expected pixels absent")?.iter().map(|p|p.as_u64().unwrap()as u32).collect();
        let mismatches=actual.iter().zip(&expected).filter(|(a,b)|a!=b).count();
        if actual.len()!=expected.len()||mismatches!=0{return Err(format!("original raster mismatch {name}: {mismatches}"));}
        Ok(json!({"name":name,"pixels":actual.len(),"mismatches":mismatches,"sha256":sha256(&output)}))
    };
    let primary=bitmap(&back["source_pixels"])?;let black=Bitmap{pixels:vec![0;48],..primary.clone()};let mut cases=Vec::new();
    for c in back["cases"].as_array().ok_or("BackF cases absent")?{
        let xy=[c["source_xy"][0].as_i64().unwrap()as i32,c["source_xy"][1].as_i64().unwrap()as i32];
        let out=backf(&primary,if c["secondary"]==0x7fff{None}else{Some(&black)},xy,[0,0],c["strength"].as_i64().unwrap()as i32,4,3);
        cases.push(compare(c["name"].as_str().unwrap(),out,&c["pixels"])?);
    }
    let bg=bitmap(&rip["source_pixels"])?;
    for c in rip["cases"].as_array().ok_or("ripple cases absent")?{
        let v=&c["vector"];let mut raw=Vec::new();raw.extend_from_slice(&(v[0].as_i64().unwrap()as i16).to_le_bytes());raw.extend_from_slice(&(v[1].as_i64().unwrap()as i16).to_le_bytes());raw.extend_from_slice(&(v[2].as_i64().unwrap()as u16).to_le_bytes());
        let map=Bitmap{format:6,bpp:6,pixels:raw.repeat(12),..bg.clone()};
        let out=ripple(&bg,&map,&[[0,0],[4,4],[0,0],[-4,-4]],c["flag"]!=0)?;
        cases.push(compare(c["name"].as_str().unwrap(),out,&c["pixels"])?);
    }
    println!("{}",json!({"schema":"np.raster-original-differential/1","passed":true,"cases":cases}));Ok(())
}
