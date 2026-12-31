// Copyright Epic Games, Inc. All Rights Reserved.
// Use of this file is governed by the Unreal Engine End User License Agreement in LICENSE.txt (https://www.unrealengine.com/eula), unless a custom license from Epic governs its use.

#include "GameRepositoryGameMode.h"
#include "OniHeroCharacter.h"

AGameRepositoryGameMode::AGameRepositoryGameMode()
{
	// OniHunter tutorial: player pawn is the hero character (WASD + first-person camera).
	DefaultPawnClass = AOniHeroCharacter::StaticClass();
}