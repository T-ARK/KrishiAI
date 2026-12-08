"""Multilingual AI Farming Assistant routes with per-user & per-IP limits and upload hardening."""

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Path as ApiPath, Request, UploadFile, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.rate_limit import ai_rate_limit, get_client_ip, get_user_or_ip_key, limiter
from app.core.security import get_current_user, is_local_file_url, resign_stored_file_url
from app.models.models import Conversation, Message, User
from app.schemas.schemas import (
    ChatRequest,
    ChatResponse,
    ConversationDetailOut,
    ConversationOut,
    MessageOut,
    sanitize_clean_text,
    validate_language_code,
)
from app.services.ai_assistant import run_ai_assistant
from app.services.plant_doctor import (
    analyze_plant_image,
    read_upload_with_limit,
    save_clean_image_locally,
    validate_and_save_image,
)
from app.services.supabase_rest import (
    is_supabase_user,
    sb_delete,
    sb_insert,
    sb_patch,
    sb_resign_storage_url,
    sb_select,
    sb_select_one,
    sb_upload_plant_image,
    sb_user_context,
)

router = APIRouter(prefix="/api/ai", tags=["AI Farming Assistant"])


def _sign_message_image(msg_data: dict | Message, user: User) -> MessageOut:
    out = MessageOut.model_validate(msg_data)
    if out.image_path:
        if is_local_file_url(out.image_path):
            out.image_path = resign_stored_file_url(out.image_path, user.id)
        elif is_supabase_user(user):
            token, _, _ = sb_user_context(user)
            out.image_path = sb_resign_storage_url(token, out.image_path)
    return out


@router.post("/chat", response_model=ChatResponse)
@limiter.limit(ai_rate_limit, key_func=get_user_or_ip_key)
@limiter.limit(ai_rate_limit, key_func=get_client_ip)
async def chat_with_assistant(
    request: Request,
    payload: ChatRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return await _process_chat_turn(
        db=db,
        user=current_user,
        message_text=payload.message,
        conversation_id=payload.conversation_id,
        language=payload.language or current_user.preferred_language,
        crop_context=payload.crop_context,
        image_url=None,
    )


@router.post("/chat/with-image", response_model=ChatResponse)
@limiter.limit(ai_rate_limit, key_func=get_user_or_ip_key)
@limiter.limit(ai_rate_limit, key_func=get_client_ip)
async def chat_with_image_attachment(
    request: Request,
    message: str = Form(default="Please analyze this crop photograph and suggest next steps.", max_length=2000),
    conversation_id: Optional[int] = Form(default=None, gt=0),
    language: Optional[str] = Form(default=None, max_length=10),
    crop_context: Optional[str] = Form(default=None, max_length=100),
    image: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    try:
        clean_message = sanitize_clean_text(message, field_name="message", max_len=2000, allow_empty=True)
        if not clean_message:
            clean_message = "Please analyze this crop photograph and suggest next steps."
        clean_lang = validate_language_code(language, required=False) if language is not None else None
        clean_crop_context = (
            sanitize_clean_text(crop_context, field_name="crop_context", max_len=100, allow_empty=True) or None
            if crop_context is not None
            else None
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc

    raw_bytes = await read_upload_with_limit(image)
    use_sb = is_supabase_user(current_user)
    try:
        safe_name, image_url, pil_img, clean_bytes = validate_and_save_image(
            raw_bytes, image.filename or "attachment.jpg", image.content_type, save_local=not use_sb
        )
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    sb_token = None
    if use_sb:
        sb_token, auth_uid, _ = sb_user_context(current_user)
        sb_url = sb_upload_plant_image(sb_token, auth_uid, safe_name, clean_bytes, "image/jpeg")
        if sb_url:
            image_url = sb_url
        else:
            image_url = save_clean_image_locally(safe_name, clean_bytes)

    lang = clean_lang or current_user.preferred_language
    cv_diagnosis = await analyze_plant_image(
        db=db,
        pil_img=pil_img,
        image_filename=safe_name,
        image_url=image_url,
        crop_name=(clean_crop_context or "Crop Leaf").strip(),
        affected_part="Leaf",
        symptoms_text=clean_message,
        language=lang,
        supabase_token=sb_token,
    )
    metrics = cv_diagnosis.get("visual_metrics") or {}
    visual_note = (
        f"[Visual screening finding: {cv_diagnosis.get('possible_condition')}; "
        f"green={metrics.get('green_chlorophyll_pct')}%, yellow={metrics.get('yellow_chlorosis_pct')}%, "
        f"brown_lesion={metrics.get('brown_lesion_pct')}%, white_surface={metrics.get('white_surface_pct')}%, "
        f"spots={metrics.get('detected_spot_clusters')}]"
    )
    return await _process_chat_turn(
        db=db,
        user=current_user,
        message_text=clean_message,
        conversation_id=conversation_id,
        language=lang,
        crop_context=clean_crop_context,
        image_url=image_url,
        extra_prompt_context=visual_note,
        cv_diagnosis=cv_diagnosis,
    )


async def _process_chat_turn(
    db: Session,
    user: User,
    message_text: str,
    conversation_id: Optional[int],
    language: str,
    crop_context: Optional[str],
    image_url: Optional[str],
    extra_prompt_context: str = "",
    cv_diagnosis: Optional[dict] = None,
) -> ChatResponse:
    if is_supabase_user(user):
        token, auth_uid, sb_uid = sb_user_context(user)
        if conversation_id is not None:
            conv = sb_select_one(
                "conversations",
                token,
                {"id": f"eq.{conversation_id}", "auth_user_id": f"eq.{auth_uid}"},
            )
            if not conv:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        else:
            title = message_text.strip()[:72] + ("..." if len(message_text.strip()) > 72 else "")
            conv = sb_insert(
                "conversations",
                token,
                {
                    "user_id": sb_uid,
                    "auth_user_id": auth_uid,
                    "title": title or "Farming Consultation",
                    "language": language,
                    "crop_context": crop_context,
                },
            )

        history_rows = sb_select(
            "messages",
            token,
            {
                "conversation_id": f"eq.{conv['id']}",
                "auth_user_id": f"eq.{auth_uid}",
                "order": "created_at.asc",
            },
        )
        history = [{"role": m["role"], "content": m["content"]} for m in history_rows]

        user_msg = sb_insert(
            "messages",
            token,
            {
                "conversation_id": conv["id"],
                "auth_user_id": auth_uid,
                "role": "user",
                "content": message_text.strip(),
                "image_path": image_url,
                "language": language,
            },
        )

        question_for_ai = f"{message_text.strip()} {extra_prompt_context}".strip()
        structured, summary, ai_mode = await run_ai_assistant(
            db=db,
            user=user,
            question=question_for_ai,
            language=language,
            crop_hint=crop_context or conv.get("crop_context"),
            history=history,
            cv_diagnosis=cv_diagnosis,
        )

        assistant_msg = sb_insert(
            "messages",
            token,
            {
                "conversation_id": conv["id"],
                "auth_user_id": auth_uid,
                "role": "assistant",
                "content": summary,
                "structured_response": structured.model_dump(),
                "language": language,
            },
        )
        conv_updates: dict[str, object] = {
            "language": language,
            "updated_at": datetime.now(timezone.utc),
        }
        if structured.crop and not conv.get("crop_context"):
            conv_updates["crop_context"] = structured.crop[:100]
        sb_patch(
            "conversations",
            token,
            {"id": f"eq.{conv['id']}", "auth_user_id": f"eq.{auth_uid}"},
            conv_updates,
        )

        return ChatResponse(
            conversation_id=conv["id"],
            user_message=_sign_message_image(user_msg, user),
            assistant_message=_sign_message_image(assistant_msg, user),
            structured=structured,
            ai_mode=ai_mode,
            disclaimer="AI advisory is informational; consult your Krishi Vigyan Kendra (KVK) before high-risk chemical treatments.",
        )

    if conversation_id is not None:
        conv = (
            db.query(Conversation)
            .filter(Conversation.id == conversation_id, Conversation.user_id == user.id)
            .first()
        )
        if not conv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    else:
        title = message_text.strip()[:72] + ("..." if len(message_text.strip()) > 72 else "")
        conv = Conversation(
            user_id=user.id,
            title=title or "Farming Consultation",
            language=language,
            crop_context=crop_context,
        )
        db.add(conv)
        db.flush()

    history_rows = (
        db.query(Message)
        .filter(Message.conversation_id == conv.id)
        .order_by(Message.created_at.asc())
        .all()
    )
    history = [{"role": m.role, "content": m.content} for m in history_rows]

    user_msg = Message(
        conversation_id=conv.id,
        role="user",
        content=message_text.strip(),
        image_path=image_url,
        language=language,
    )
    db.add(user_msg)
    db.flush()

    question_for_ai = f"{message_text.strip()} {extra_prompt_context}".strip()
    structured, summary, ai_mode = await run_ai_assistant(
        db=db,
        user=user,
        question=question_for_ai,
        language=language,
        crop_hint=crop_context or conv.crop_context,
        history=history,
        cv_diagnosis=cv_diagnosis,
    )

    assistant_msg = Message(
        conversation_id=conv.id,
        role="assistant",
        content=summary,
        structured_response=structured.model_dump(),
        language=language,
    )
    db.add(assistant_msg)
    conv.language = language
    if structured.crop and not conv.crop_context:
        conv.crop_context = structured.crop[:100]
    db.commit()
    db.refresh(user_msg)
    db.refresh(assistant_msg)

    return ChatResponse(
        conversation_id=conv.id,
        user_message=_sign_message_image(user_msg, user),
        assistant_message=_sign_message_image(assistant_msg, user),
        structured=structured,
        ai_mode=ai_mode,
        disclaimer="AI advisory is informational; consult your Krishi Vigyan Kendra (KVK) before high-risk chemical treatments.",
    )


@router.get("/conversations", response_model=list[ConversationOut])
def list_conversations(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        rows = sb_select(
            "conversations",
            token,
            {"auth_user_id": f"eq.{auth_uid}", "order": "updated_at.desc"},
        )
        return [ConversationOut.model_validate(r) for r in rows]

    rows = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .order_by(Conversation.updated_at.desc())
        .all()
    )
    return [ConversationOut.model_validate(r) for r in rows]


@router.get("/conversations/{conversation_id}", response_model=ConversationDetailOut)
def get_conversation(
    conversation_id: int = ApiPath(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        conv = sb_select_one(
            "conversations",
            token,
            {"id": f"eq.{conversation_id}", "auth_user_id": f"eq.{auth_uid}"},
        )
        if not conv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        msgs = sb_select(
            "messages",
            token,
            {
                "conversation_id": f"eq.{conversation_id}",
                "auth_user_id": f"eq.{auth_uid}",
                "order": "created_at.asc",
            },
        )
        conv_out = ConversationOut.model_validate(conv)
        return ConversationDetailOut(
            **conv_out.model_dump(),
            messages=[_sign_message_image(m, current_user) for m in msgs],
        )

    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    conv_out = ConversationOut.model_validate(conv)
    return ConversationDetailOut(
        **conv_out.model_dump(),
        messages=[_sign_message_image(m, current_user) for m in conv.messages],
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_conversation(
    conversation_id: int = ApiPath(..., gt=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if is_supabase_user(current_user):
        token, auth_uid, _ = sb_user_context(current_user)
        deleted = sb_delete(
            "conversations",
            token,
            {"id": f"eq.{conversation_id}", "auth_user_id": f"eq.{auth_uid}"},
        )
        if not deleted:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
        return None

    conv = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id, Conversation.user_id == current_user.id)
        .first()
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    db.delete(conv)
    db.commit()
    return None
