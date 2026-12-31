// Concrete game mode for the OniHunter tutorial.
#include "OniGameMode.h"
#include "OniHeroCharacter.h"

AOniGameMode::AOniGameMode()
{
	// Player pawn: hero character (third-person view, WASD, courtyard bounds clamp).
	DefaultPawnClass = AOniHeroCharacter::StaticClass();
}