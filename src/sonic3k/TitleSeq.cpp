// Sonic 3 & Knuckles TitleSeq. Not the original title sequence yet: the title scene goes straight on to
// Angel Island Act 1, so the game can be played until the title screen and its menus are reconstructed.
#include "Objects.hpp"

namespace s3k {

ObjectTitleSeq *TitleSeq = nullptr;

namespace {

void TitleSeq_Update(void) {}
void TitleSeq_LateUpdate(void) {}

void TitleSeq_StaticUpdate(void)
{
    RSDK.SetScene("Regular Stages", "Angel Island Zone 1");
    RSDK.LoadScene();
}

void TitleSeq_Draw(void) {}
void TitleSeq_Create(void *data) { (void)data; }
void TitleSeq_StageLoad(void)
{
    TitleSeq->active = ACTIVE_ALWAYS;
    Player_NewGame(); // the title starts a new game: 3 lives, no score
}
void TitleSeq_Serialize(void) {}

} // namespace

void TitleSeq_Register()
{
    RSDK.RegisterObject(reinterpret_cast<void **>(&TitleSeq), "TitleSeq", sizeof(EntityTitleSeq), sizeof(ObjectTitleSeq), TitleSeq_Update,
                        TitleSeq_LateUpdate, TitleSeq_StaticUpdate, TitleSeq_Draw, TitleSeq_Create, TitleSeq_StageLoad, nullptr, nullptr,
                        TitleSeq_Serialize, nullptr);
}

} // namespace s3k
