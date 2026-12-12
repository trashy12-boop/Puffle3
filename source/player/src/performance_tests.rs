use super::*;
use std::{borrow::Cow,hint::black_box,time::Instant};
use tiny_skia as sk;
use ruffle_render::{backend::RenderBackend,commands::CommandHandler,bitmap::PixelSnapping,matrix::Matrix,transform::Transform};

#[test]
fn unchanged_bitmap_borrows_pixels_and_keeps_premultiplied_alpha(){
 let b=sk::Pixmap::from_vec(vec![23,47,63,127],sk::IntSize::from_wh(1,1).unwrap()).unwrap();
 let p=renderer::bitmap_pixels(&b,&swf::ColorTransform::IDENTITY);
 assert!(matches!(p,Cow::Borrowed(_)));assert_eq!(p.data(),b.data());
}

#[test]
fn bitmap_fast_path_and_texture_updates_render_correctly(){
 let mut r=renderer::SoftwareRenderer::new(16,16);
 let bytes=vec![255u8;8*8*4];
 let b=r.register_bitmap(ruffle_render::bitmap::Bitmap::new(8,8,ruffle_render::bitmap::BitmapFormat::Rgba,bytes)).unwrap();
 let mut t=Transform::default();t.matrix=Matrix::scale(2.,2.);
 r.render_bitmap(b.clone(),t.clone(),true,PixelSnapping::Never,ruffle_render::bitmap::PixelRegion::for_whole_size(8,8));
 assert_eq!(r.pixels.pixel(6,6).unwrap().red(),255);
 let green=[0,255,0,255].repeat(64);
 r.update_texture(&b,ruffle_render::bitmap::Bitmap::new(8,8,ruffle_render::bitmap::BitmapFormat::Rgba,green),ruffle_render::bitmap::PixelRegion::for_whole_size(8,8)).unwrap();
 r.render_bitmap(b,t,false,PixelSnapping::Never,ruffle_render::bitmap::PixelRegion::for_whole_size(8,8));
 assert_eq!(r.pixels.pixel(6,6).unwrap().red(),0);assert_eq!(r.pixels.pixel(6,6).unwrap().green(),255);
}

#[test]
#[ignore = "release-only synthetic renderer benchmark, not console game FPS"]
fn bitmap_workload_benchmark(){
 // The source is larger than its on-screen sprite. This exposes the old
 // unconditional scan of every source texel, even outside the drawn area.
 let mut b=sk::Pixmap::new(1024,1024).unwrap();b.fill(sk::Color::from_rgba8(20,80,150,255));
 let ct=swf::ColorTransform::IDENTITY;
 let mut out=sk::Pixmap::new(320,240).unwrap();let iterations=200;
 let draw=|out:&mut sk::Pixmap,p:&sk::Pixmap|{
  let mut paint=sk::PixmapPaint::default();paint.quality=sk::FilterQuality::Bilinear;
  out.draw_pixmap(0,0,p.as_ref(),&paint,sk::Transform::from_scale(0.0625,0.0625),None);
 };
 let start=Instant::now();for _ in 0..iterations{let p=renderer::transform_bitmap(black_box(&b),black_box(&ct));draw(&mut out,&p);black_box(out.data());}let old=start.elapsed();
 let reference=out.data().to_vec();out.fill(sk::Color::TRANSPARENT);
 let start=Instant::now();for _ in 0..iterations{let p=renderer::bitmap_pixels(black_box(&b),black_box(&ct));draw(&mut out,&p);black_box(out.data());}let new=start.elapsed();
 assert_eq!(reference,out.data());
 println!("HOST SYNTHETIC bitmap draws={iterations} source=1024x1024 sprite=64x64 old_ms={:.3} new_ms={:.3} ratio={:.2}x eliminated_temp_bytes_per_draw={}",old.as_secs_f64()*1000.,new.as_secs_f64()*1000.,old.as_secs_f64()/new.as_secs_f64(),b.data().len());
}

#[test]
fn opaque_sprite_matches_pattern_and_rejects_unsafe_copies() {
    use ruffle_render::bitmap::PixelRegion;
    use swf::Twips;
    let mut sprite = sk::Pixmap::new(7, 5).unwrap();
    for (n, p) in sprite.data_mut().chunks_exact_mut(4).enumerate() {
        p.copy_from_slice(&[n as u8, (n * 7) as u8, 183, 255]);
    }
    let region = PixelRegion::for_whole_size(7, 5);
    let translate = |x, y| Matrix::translate(Twips::new(x), Twips::new(y));
    let mut background = sk::Pixmap::new(13, 9).unwrap();
    background.fill(sk::Color::from_rgba8(20, 40, 60, 90));
    for (x,y) in [(0,0), (3,2), (6,4)] {
        for filter in [sk::FilterQuality::Nearest, sk::FilterQuality::Bilinear] {
            let mut actual = background.clone();
            let mut expected = background.clone();
            let mut paint = sk::Paint::default();
            paint.shader = sk::Pattern::new(sprite.as_ref(), sk::SpreadMode::Pad,
                filter, 1., sk::Transform::identity());
            expected.fill_rect(sk::Rect::from_xywh(0.,0.,7.,5.).unwrap(), &paint,
                sk::Transform::from_translate(x as f32,y as f32), None);
            assert!(renderer::copy_opaque_sprite(&mut actual, &sprite, translate(x*20,y*20), &region));
            assert_eq!(actual.data(), expected.data());
        }
    }
    let mut dst = background.clone();
    for m in [translate(-20,0), translate(1,0), translate(0,101),
              translate(140,0), translate(0,100), Matrix::scale(2.,1.)] {
        assert!(!renderer::copy_opaque_sprite(&mut dst, &sprite, m, &region));
    }
    let crop = PixelRegion { x_min: 1, ..region };
    assert!(!renderer::copy_opaque_sprite(&mut dst, &sprite, translate(0,0), &crop));
    *sprite.data_mut().last_mut().unwrap() = 254;
    assert!(!renderer::copy_opaque_sprite(&mut dst, &sprite, translate(0,0), &region));
    assert_eq!(dst.data(), background.data());
}
